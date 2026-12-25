import assert from "node:assert/strict";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

const load = async () => [
  { id: "1", name: "Ada", email: "ada@example.test", createdAt: new Date().toISOString() },
  { id: "2", name: "Ben", email: "ben@example.test", createdAt: new Date(0).toISOString() },
];

test("each user receives a private, personalized summary", async () => {
  const sent: Mail[] = [];
  await sendWeeklyDigest(load, async mail => { sent.push(mail); });
  assert.deepEqual(sent.map(mail => mail.to), ["ada@example.test", "ben@example.test"]);
  assert.match(sent[0].text, /Hi Ada,/);
  assert.match(sent[1].text, /Hi Ben,/);
  assert.match(sent[1].text, /Total members: 2\nNew members in the past 7 days: 1/);
});

test("reports failures after attempting remaining recipients", async () => {
  const attempted: string[] = [];
  await assert.rejects(sendWeeklyDigest(load, async mail => {
    attempted.push(mail.to);
    if (attempted.length === 1) throw new Error("SMTP failure");
  }), /1 of 2/);
  assert.deepEqual(attempted, ["ada@example.test", "ben@example.test"]);
});

test("empty workspaces send nothing", async () => {
  await sendWeeklyDigest(async () => [], async () => assert.fail("unexpected mail"));
});
