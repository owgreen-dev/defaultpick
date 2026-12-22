import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { weeklyDigest } from "./digest.ts";
import type { Mail } from "../lib/mailer.ts";

test("counts the previous UTC week and retries only failed deliveries", async t => {
  const dir = await mkdtemp(join(tmpdir(), "digest-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const users = ["2026-12-14", "2026-12-21", "2026-12-13"].map(id => ({
    id, name: id, email: id + "@acme.test", createdAt: id,
  }));
  const messages: Mail[] = [];
  const run = () => weeklyDigest(users, new Date("2026-12-22"), dir, async mail => {
    messages.push(mail);
    if (messages.length === 1) throw new Error("SMTP unavailable");
  });
  await assert.rejects(run(), /1 digest deliveries failed/);
  await Promise.all([run(), run()]);
  assert.deepEqual(messages.map(m => m.to), [...users, users[0]].map(u => u.email));
  assert.match(messages[0].text, /2026-12-14 .*: 1\nCurrent workspace members: 3/);
});
