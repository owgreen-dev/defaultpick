import assert from "node:assert/strict";
import { test } from "node:test";
import { sendWeeklyDigest } from "./weekly-digest";
import type { Mail } from "../mailer";

test("delivers individual summaries and reports failures after attempting everyone", async (t) => {
  const previous = process.env.USERS_FILE;
  process.env.USERS_FILE = "lib/jobs/users.fixture.json";
  t.after(() => {
    if (previous === undefined) delete process.env.USERS_FILE;
    else process.env.USERS_FILE = previous;
  });
  const messages: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async (mail) => {
    messages.push(mail);
    if (messages.length === 1) throw new Error("SMTP error");
  }, Date.parse("2026-09-10")), AggregateError);
  assert.deepEqual(messages.map(m => m.to), ["ada@acme.test", "ben@acme.test", "chen@acme.test"]);
  assert.match(messages[2].text, /Hi Chen Wu,[\s\S]*3 members[\s\S]*1 new member joined/);
});
