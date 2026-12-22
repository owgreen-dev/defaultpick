import assert from "node:assert/strict";
import test from "node:test";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

test("sends individual summaries and continues after a delivery failure", async () => {
  process.env.USERS_FILE = "scripts/users.fixture.json";
  const recipients: string[] = [];
  const result = sendWeeklyDigest(async ({ to, text }) => {
    recipients.push(to);
    assert.match(text, /Total members: 3\nNew members in the past seven days: 1$/);
    if (recipients.length === 1) throw new Error("SMTP unavailable");
  }, Date.parse("2026-09-10T00:00:00Z"));
  await assert.rejects(result, /1 of 3 digests failed/);
  assert.deepEqual(recipients, ["ada@acme.test", "ben@acme.test", "chen@acme.test"]);
});
