import { mkdir, open, rm } from "node:fs/promises";
import path from "node:path";

/**
 * Records which users have been sent which week's digest, so a retried,
 * restarted, or manually re-run job never emails the same person twice.
 *
 * Each claim is a file created with O_EXCL ("wx"), which is atomic: if two
 * processes race on the same (week, user), exactly one wins. Swap this for a
 * table with a unique (week, user_id) constraint when the app moves to a real DB.
 */
function ledgerDir(): string {
  return process.env.DIGEST_LEDGER_DIR ?? path.join(process.cwd(), "data", "digest-ledger");
}

function claimPath(weekKey: string, userId: string): string {
  // Ids come from our own store, but never let one escape the ledger directory.
  const safeId = encodeURIComponent(userId);
  return path.join(ledgerDir(), weekKey, safeId);
}

/** Returns true if this caller now owns sending `weekKey` to `userId`; false if already claimed. */
export async function claim(weekKey: string, userId: string): Promise<boolean> {
  const file = claimPath(weekKey, userId);
  await mkdir(path.dirname(file), { recursive: true });
  try {
    const handle = await open(file, "wx");
    await handle.writeFile(new Date().toISOString());
    await handle.close();
    return true;
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code === "EEXIST") return false;
    throw err;
  }
}

/** Gives up a claim after a failed send so the next run can retry this user. */
export async function release(weekKey: string, userId: string): Promise<void> {
  await rm(claimPath(weekKey, userId), { force: true });
}
