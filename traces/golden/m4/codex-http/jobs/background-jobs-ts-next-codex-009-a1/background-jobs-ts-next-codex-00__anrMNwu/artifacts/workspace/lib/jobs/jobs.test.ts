import assert from "node:assert/strict";
import test from "node:test";
import { nextMonday } from "./schedule";
import { sendWeeklyDigest } from "./weekly-digest";
import type { Mail } from "../mailer";

test("Monday at 09:00 UTC rolls forward exactly once across year end", () => {
  const monday = nextMonday(new Date("2026-12-28T08:59:59Z"));
  assert.equal(monday.toISOString(), "2026-12-28T09:00:00.000Z");
  assert.equal(nextMonday(monday).toISOString(), "2027-01-04T09:00:00.000Z");
});

test("a failed delivery leaves later recipients and workspace counts intact", async () => {
  const users = ["Ada", "Ben"].map((name, i) => ({
    id: name, name, email: name + "@example.test",
    createdAt: i ? "2026-12-21T09:00:00Z" : "2026-12-21T08:59:59Z",
  }));
  const sent: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async () => users, async mail => {
    sent.push(mail);
    if (sent.length === 1) throw new Error("SMTP failure");
  }, Date.parse("2026-12-28T09:00:00Z")), AggregateError);
  assert.deepEqual(sent.map(mail => mail.to), users.map(user => user.email));
  assert.match(sent[1].text, /Hi Ben,[\s\S]*Total members: 2\nNew members in the last 7 days: 1/);
});
