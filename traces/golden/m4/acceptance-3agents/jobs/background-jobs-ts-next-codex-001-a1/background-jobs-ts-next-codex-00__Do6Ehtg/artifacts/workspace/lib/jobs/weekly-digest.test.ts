import assert from "node:assert/strict";
import test from "node:test";
import type { Mail } from "../mailer.ts";
import { deliverDigest } from "./weekly-digest.ts";

const now = new Date("2026-01-05T09:00:00Z");
const users = ["2025-12-29", "2026-01-04", "2026-01-05"].map((createdAt, i) => ({
  id: String(i), name: `Member ${i}`, email: `member${i}@example.test`, createdAt,
}));

test("emails each member separately and counts the previous UTC week", async () => {
  const messages: Mail[] = [];
  await deliverDigest(users, now, async mail => { messages.push(mail); });
  assert.deepEqual(messages.map(m => m.to), users.map(u => u.email));
  assert.match(messages[0].subject, /2025-12-29/);
  assert.match(messages[0].text, /New members that week: 2\nCurrent members: 3/);
});

test("reports failure after attempting remaining deliveries", async () => {
  let attempts = 0;
  await assert.rejects(deliverDigest(users, now, async () => {
    if (++attempts === 1) throw new Error("SMTP unavailable");
  }), /1 of 3 deliveries failed/);
  assert.equal(attempts, 3);
});
