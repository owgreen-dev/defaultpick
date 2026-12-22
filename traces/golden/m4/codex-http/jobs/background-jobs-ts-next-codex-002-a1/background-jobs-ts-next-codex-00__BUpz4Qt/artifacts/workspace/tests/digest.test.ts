import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";
import type { Mail } from "../lib/mailer";

test("UTC boundaries, preview, failure isolation and concurrent retries", async t => {
  const stateDir = await mkdtemp(join(tmpdir(), "digest-"));
  t.after(() => rm(stateDir, { recursive: true }));
  const delivered: Mail[] = [];
  const options = {
    stateDir,
    now: new Date("2026-12-22T09:00:00Z"),
    users: async () => ["14", "21"].map(id => ({
      id, name: id, email: id + "@example.test", createdAt: `2026-12-${id}T00:00:00Z`,
    })),
    send: async (mail: Mail) => { delivered.push(mail); },
  };
  await sendWeeklyDigest({ ...options, dryRun: true });
  assert.equal(delivered.length, 0);
  await assert.rejects(sendWeeklyDigest({ ...options, send: async mail => {
    if (mail.to.startsWith("14")) throw new Error("SMTP unavailable");
    await options.send(mail);
  }}), AggregateError);
  assert.match(delivered[0].text, /New members last week: 1\nCurrent members: 2/);
  await Promise.all([sendWeeklyDigest(options), sendWeeklyDigest(options)]);
  assert.deepEqual(delivered.map(mail => mail.to), ["21@example.test", "14@example.test"]);
});
