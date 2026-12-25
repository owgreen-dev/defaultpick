import assert from "node:assert/strict";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

test("sends individual summaries and continues after a delivery failure", async () => {
  const users = ["Ada", "Ben"].map((name, i) => ({
    id: name, name, email: name + "@example.org",
    createdAt: i ? "2026-01-05T09:00:00Z" : "2026-01-05T08:59:59Z",
  }));
  const attempts: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async () => users, async mail => {
    attempts.push(mail);
    if (attempts.length === 1) throw new Error("SMTP unavailable");
  }, Date.parse("2026-01-12T09:00:00Z")), /1 recipients/);
  assert.deepEqual(attempts.map(mail => mail.to), users.map(user => user.email));
  assert.match(attempts[1].text, /Hi Ben,\n\nNew members in the past 7 days: 1\nTotal workspace members: 2/);
});
