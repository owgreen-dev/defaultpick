import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { getUsers, type User } from "@/lib/db";
import { sendMail, type Mail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const SEND_CONCURRENCY = 5;
const MAX_ATTEMPTS = 3;
const LEDGER_WEEKS_KEPT = 12;

export type DigestOptions = {
  /** Reference time for the run (defaults to now). */
  now?: Date;
  /** IANA timezone used to decide which week this run belongs to. */
  timezone?: string;
  /** Override the mail sender (tests). */
  send?: (mail: Mail) => Promise<void>;
};

export type DigestResult = {
  week: string;
  sent: number;
  skipped: number;
  failed: { userId: string; error: string }[];
};

/**
 * Sends the weekly digest email to every user.
 *
 * Idempotent per (week, user): each successful send is recorded in a ledger
 * before moving on, so re-running the job (manual retry, restart mid-run,
 * overlapping trigger) only emails users who haven't received this week's
 * digest yet. Delivery is at-least-once: a crash between SMTP accepting the
 * message and the ledger write can cause one duplicate for that user.
 *
 * One user's failure never aborts the run; failures are retried with backoff
 * and then reported in the result.
 */
export async function sendWeeklyDigest(opts: DigestOptions = {}): Promise<DigestResult> {
  const now = opts.now ?? new Date();
  const timezone = opts.timezone ?? process.env.DIGEST_TZ ?? "UTC";
  const send = opts.send ?? sendMail;
  const week = isoWeekKey(now, timezone);

  const users = await getUsers();
  const ledger = await readLedger();
  const alreadySent = ledger[week] ?? {};
  ledger[week] = alreadySent;

  const pending = users.filter((u) => !alreadySent[u.id]);
  const newMembers = users.filter((u) => {
    const joined = Date.parse(u.createdAt);
    return joined > now.getTime() - WEEK_MS && joined <= now.getTime();
  });

  const result: DigestResult = { week, sent: 0, skipped: users.length - pending.length, failed: [] };

  // Serialize ledger writes so concurrent sends never clobber each other.
  let ledgerWrite = Promise.resolve();
  const recordSent = (userId: string) => {
    alreadySent[userId] = new Date().toISOString();
    ledgerWrite = ledgerWrite.then(() => writeLedger(pruneLedger(ledger)));
    return ledgerWrite;
  };

  await forEachLimit(pending, SEND_CONCURRENCY, async (user) => {
    try {
      await withRetry(() => send(buildDigest(user, users.length, newMembers, week)));
      await recordSent(user.id);
      result.sent++;
    } catch (err) {
      result.failed.push({ userId: user.id, error: err instanceof Error ? err.message : String(err) });
    }
  });
  await ledgerWrite;

  return result;
}

function buildDigest(user: User, memberCount: number, newMembers: User[], week: string): Mail {
  const others = newMembers.filter((m) => m.id !== user.id);
  const firstName = user.name.split(" ")[0] || user.name;

  const lines = [
    `Hi ${firstName},`,
    "",
    `Here's what happened in your Acme workspace this week (${week}).`,
    "",
    `Members: ${memberCount}`,
    others.length
      ? `New this week: ${others.map((m) => m.name).join(", ")}`
      : "No new members joined this week.",
    "",
    "— The Acme team",
  ];

  const html = `<p>Hi ${escapeHtml(firstName)},</p>
<p>Here's what happened in your Acme workspace this week (${escapeHtml(week)}).</p>
<ul>
  <li>Members: ${memberCount}</li>
  <li>${
    others.length
      ? `New this week: ${others.map((m) => escapeHtml(m.name)).join(", ")}`
      : "No new members joined this week."
  }</li>
</ul>
<p>— The Acme team</p>`;

  return { to: user.email, subject: `Your Acme weekly digest (${week})`, text: lines.join("\n"), html };
}

// ---------- week key ----------

/** ISO-8601 week ("2026-W52") of `date` as seen in `timeZone`. */
export function isoWeekKey(date: Date, timeZone: string): string {
  const [y, m, d] = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" })
    .format(date)
    .split("-")
    .map(Number);
  const local = new Date(Date.UTC(y, m - 1, d));
  const dayNum = local.getUTCDay() || 7; // Mon=1..Sun=7
  local.setUTCDate(local.getUTCDate() + 4 - dayNum); // Thursday of this ISO week
  const isoYear = local.getUTCFullYear();
  const week = Math.ceil(((local.getTime() - Date.UTC(isoYear, 0, 1)) / 86_400_000 + 1) / 7);
  return `${isoYear}-W${String(week).padStart(2, "0")}`;
}

// ---------- send ledger ----------

/** week -> userId -> sentAt */
type Ledger = Record<string, Record<string, string>>;

function ledgerFile(): string {
  return process.env.DIGEST_LEDGER_FILE ?? path.join(process.cwd(), "data", "digest-ledger.json");
}

async function readLedger(): Promise<Ledger> {
  try {
    return JSON.parse(await readFile(ledgerFile(), "utf8")) as Ledger;
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code === "ENOENT") return {};
    throw err; // corrupt ledger: fail loudly rather than re-send to everyone
  }
}

/** Atomic write: temp file + rename, so a crash never leaves a half-written ledger. */
async function writeLedger(ledger: Ledger): Promise<void> {
  const file = ledgerFile();
  await mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  await writeFile(tmp, JSON.stringify(ledger, null, 2));
  await rename(tmp, file);
}

function pruneLedger(ledger: Ledger): Ledger {
  for (const key of Object.keys(ledger).sort().slice(0, -LEDGER_WEEKS_KEPT)) delete ledger[key];
  return ledger;
}

// ---------- helpers ----------

async function withRetry<T>(fn: () => Promise<T>): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await fn();
    } catch (err) {
      if (attempt >= MAX_ATTEMPTS) throw err;
      await new Promise((r) => setTimeout(r, 1000 * 2 ** (attempt - 1)));
    }
  }
}

async function forEachLimit<T>(items: T[], limit: number, fn: (item: T) => Promise<void>): Promise<void> {
  let next = 0;
  const workers = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (next < items.length) await fn(items[next++]);
  });
  await Promise.all(workers);
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}
