import assert from "node:assert/strict";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

const now = Date.parse("2026-12-21T09:00:00Z");
const loadUsers = async () => ["Ada", "Ben"].map((name, i) => ({
  id: name,
  name,
  email: name + "@example.test",
  createdAt: new Date(now - 604800000 - i).toISOString(),
}));

test("personalizes each message and includes the seven-day boundary", async () => {
  const sent: Mail[] = [];
  await sendWeeklyDigest({ now, loadUsers, deliver: async mail => { sent.push(mail); } });
  assert.deepEqual(sent.map(m => m.to), ["Ada@example.test", "Ben@example.test"]);
  assert.match(sent[0].text, /Hi Ada,[\s\S]*2 members[\s\S]*7 days: 1/);
  assert.match(sent[1].text, /Hi Ben,/);
});

test("continues after a delivery error and fails the run", async () => {
  let attempts = 0;
  await assert.rejects(sendWeeklyDigest({
    loadUsers,
    deliver: async () => {
      if (++attempts === 1) throw new Error("SMTP error");
    },
  }), AggregateError);
  assert.equal(attempts, 2);
});
