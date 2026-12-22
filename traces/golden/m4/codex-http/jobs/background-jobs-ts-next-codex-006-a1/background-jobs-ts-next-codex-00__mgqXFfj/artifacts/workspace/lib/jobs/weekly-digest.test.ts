import assert from "node:assert/strict";
import test from "node:test";
import { sendWeeklyDigest } from "./weekly-digest.ts";

test("continues after a failed delivery and reports the failed user", async () => {
  const users = ["01", "02", "09"].map(day => ({
    id: day, name: day, email: day + "@example.test", createdAt: `2026-03-${day}T00:00:00Z`,
  }));
  const recipients: string[] = [];
  const bodies: string[] = [];
  await assert.rejects(sendWeeklyDigest(async () => users, async mail => {
    recipients.push(mail.to);
    bodies.push(mail.text);
    if (mail.to === users[0].email) throw new Error("SMTP unavailable");
  }, new Date("2026-03-09T00:00:00Z")), /user IDs: 01/);
  assert.deepEqual(recipients, users.map(user => user.email));
  for (const body of bodies) assert.match(body, /3 members.*seven days: 1/s);
});

test("empty workspace sends nothing", async () => {
  await sendWeeklyDigest(async () => [], async () => assert.fail());
});
