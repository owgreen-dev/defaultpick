import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { sendWeeklyDigest } from "./weekly-digest.ts";

test("weekly boundaries, isolated failures and retries", async t => {
  const dir = await mkdtemp(join(tmpdir(), "digest-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  process.env.DIGEST_DIR = dir;
  process.env.USERS_FILE = join(dir, "users.json");
  const users = ["2026-12-14", "2026-12-21"].map((createdAt, i) => ({
    id: String(i), name: "Member", email: `member${i}@example.org`, createdAt
  }));
  await writeFile(process.env.USERS_FILE, JSON.stringify(users));
  const now = new Date("2026-12-21T09:00Z");
  const delivered: string[] = [];
  await assert.rejects(sendWeeklyDigest(now, async mail => {
    if (mail.to === users[0].email) throw new Error("offline");
    delivered.push(mail.to);
  }), /Failed to send 1/);
  await sendWeeklyDigest(now, async mail => {
    assert.match(mail.text, /New members last week: 1\nCurrent workspace members: 2/);
    delivered.push(mail.to);
  });
  assert.deepEqual(delivered, [users[1].email, users[0].email]);
  await sendWeeklyDigest(new Date("2026-12-28"), async mail => { delivered.push(mail.to); });
  assert.equal(delivered.length, 4);
});
