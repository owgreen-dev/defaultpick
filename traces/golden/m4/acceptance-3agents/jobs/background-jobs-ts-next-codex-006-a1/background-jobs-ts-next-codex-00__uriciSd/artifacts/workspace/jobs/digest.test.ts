import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { digest } from "./digest.ts";

test("counts the previous UTC week and retries only failed recipients", async t => {
  const state = await mkdtemp(join(tmpdir(), "digest-"));
  t.after(() => rm(state, { recursive: true, force: true }));
  const now = new Date("2026-01-05T09:00Z");
  const users = ["2025-12-29", "2026-01-05"].map((createdAt, i) => ({
    id: String(i), name: String(i), email: i + "@example.test", createdAt,
  }));
  await assert.rejects(digest(users, now, async mail => {
    if (mail.to === users[0].email) throw new Error("offline");
  }, state), /1 digest deliveries failed/);
  const retry = await digest(users, now, async mail => {
    assert.equal(mail.to, users[0].email);
    assert.match(mail.text, /New members: 1/);
  }, state);
  assert.deepEqual(retry, { week: "2025-12-29", processed: 1, skipped: 1 });
});
