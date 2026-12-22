import assert from "node:assert/strict";
import test from "node:test";
import type { Mail } from "../mailer";
import { deliverDigest } from "./weekly-digest";

test("sends individually and reports failures after attempting every user", async () => {
  const users = ["Ada", "Ben", "Chen"].map((name, index) => ({
    id: name, name, email: `${name}@example.test`,
    createdAt: `2026-01-0${index + 1}T00:00:00Z`,
  }));
  const attempts: Mail[] = [];
  await assert.rejects(deliverDigest(users, async mail => {
    attempts.push(mail);
    if (attempts.length === 1) throw new Error("SMTP failure");
  }, Date.parse("2026-01-09T00:00:00Z")), /1 of 3/);

  assert.deepEqual(attempts.map(mail => mail.to), users.map(user => user.email));
  assert.match(attempts[1].text, /Hi Ben,/);
  assert.match(attempts[1].text, /Workspace members: 3/);
  assert.match(attempts[1].text, /past 7 days: 2/);
});
