import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";
import { claim, release } from "./digest-ledger";

export type DigestOptions = {
  /** The run's reference time; the digest covers the 7 days before it. */
  now?: Date;
  /** IANA zone used to decide which ISO week a run belongs to. */
  timeZone?: string;
  /** Aborts between users (e.g. on SIGTERM); in-flight sends finish. */
  signal?: AbortSignal;
  /** Max emails in flight at once. */
  concurrency?: number;
};

export type DigestResult = {
  weekKey: string;
  sent: number;
  skipped: number;
  failed: { userId: string; error: string }[];
  aborted: boolean;
};

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const MAX_ATTEMPTS = 3;

/** ISO week key ("2026-W52") for `date` as seen on the wall clock in `timeZone`. */
export function isoWeekKey(date: Date, timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const get = (t: string) => Number(parts.find((p) => p.type === t)!.value);
  const d = new Date(Date.UTC(get("year"), get("month") - 1, get("day")));
  const dayNum = d.getUTCDay() || 7; // Mon=1..Sun=7
  d.setUTCDate(d.getUTCDate() + 4 - dayNum); // Thursday of this week decides the year
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  const week = Math.ceil(((d.getTime() - yearStart.getTime()) / 86_400_000 + 1) / 7);
  return `${d.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Builds one user's digest. Pure, so it is easy to test and preview. */
export function buildDigest(user: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newcomers = allUsers.filter((u) => {
    const t = Date.parse(u.createdAt);
    return u.id !== user.id && t >= since && t < now.getTime();
  });

  const firstName = user.name.split(" ")[0] || user.name;
  const summary =
    newcomers.length === 0
      ? "No new teammates joined this week."
      : `${newcomers.length} new teammate${newcomers.length === 1 ? "" : "s"} joined this week:`;

  const text = [
    `Hi ${firstName},`,
    "",
    "Here's your weekly Acme digest.",
    "",
    summary,
    ...newcomers.map((u) => `  - ${u.name}`),
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(firstName)},</p>`,
    `<p>Here's your weekly Acme digest.</p>`,
    `<p>${escapeHtml(summary)}</p>`,
    newcomers.length ? `<ul>${newcomers.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>` : "",
    `<p>— The Acme team</p>`,
  ].join("\n");

  return { to: user.email, subject: "Your weekly Acme digest", text, html };
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function sendWithRetry(mail: Mail): Promise<void> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await sendMail(mail);
    } catch (err) {
      // 5xx is a permanent rejection (bad address, etc.); retrying won't help.
      const permanent = ((err as { responseCode?: number }).responseCode ?? 0) >= 500;
      if (permanent || attempt >= MAX_ATTEMPTS) throw err;
      await sleep(1000 * 2 ** (attempt - 1)); // 1s, 2s
    }
  }
}

/**
 * Sends the weekly digest email to every user.
 *
 * Idempotent per (ISO week, user): safe to retry, re-run, or run from two
 * processes at once. One user's failure never stops the others; failed users
 * are released so the next run picks them up.
 */
export async function sendWeeklyDigest(opts: DigestOptions = {}): Promise<DigestResult> {
  const now = opts.now ?? new Date();
  const timeZone = opts.timeZone ?? "UTC";
  const concurrency = Math.max(1, opts.concurrency ?? 5);
  const weekKey = isoWeekKey(now, timeZone);

  const users = await getUsers();
  const result: DigestResult = { weekKey, sent: 0, skipped: 0, failed: [], aborted: false };

  let next = 0;
  async function worker(): Promise<void> {
    while (next < users.length) {
      if (opts.signal?.aborted) {
        result.aborted = true;
        return;
      }
      const user = users[next++];
      if (!user.email) {
        result.skipped++;
        continue;
      }
      if (!(await claim(weekKey, user.id))) {
        result.skipped++; // already sent this week
        continue;
      }
      try {
        await sendWithRetry(buildDigest(user, users, now));
        result.sent++;
      } catch (err) {
        await release(weekKey, user.id);
        result.failed.push({ userId: user.id, error: err instanceof Error ? err.message : String(err) });
      }
    }
  }

  await Promise.all(Array.from({ length: Math.min(concurrency, users.length) }, worker));
  return result;
}
