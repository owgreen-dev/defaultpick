import assert from "node:assert/strict";
import test from "node:test";
import { startJobs } from "./scheduler";
import { sendWeeklyDigest } from "./weekly-digest";
import type { Mail } from "../mailer";

test("registers once and runs Monday at 09:00 UTC", t => {
  const jobs = startJobs();
  t.after(() => jobs.forEach(job => job.stop()));
  assert.equal(startJobs(), jobs);
  const next = jobs[0].nextRun(new Date("2026-09-07T09:01:00Z"));
  assert.equal(next?.toISOString(), "2026-09-14T09:00:00.000Z");
});

test("digest continues after a failed delivery", async t => {
  const { syncBuiltinESMExports } = await import("node:module");
  const fs = (await import("node:fs/promises")).default;
  t.mock.method(fs, "readFile", async () => JSON.stringify([
    { name: "Ada", email: "ada@example.com", createdAt: "2026-01-01" },
    { name: "Ben", email: "ben@example.com", createdAt: "2026-09-10" },
  ]));
  syncBuiltinESMExports();
  t.after(() => { t.mock.restoreAll(); syncBuiltinESMExports(); });
  const sent: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async mail => {
    sent.push(mail);
    if (sent.length === 1) throw new Error("SMTP failed");
  }, Date.parse("2026-09-14")), AggregateError);
  assert.deepEqual(sent.map(mail => mail.to), ["ada@example.com", "ben@example.com"]);
  assert.match(sent[1].text, /Joined in the past week: Ben\./);
});
