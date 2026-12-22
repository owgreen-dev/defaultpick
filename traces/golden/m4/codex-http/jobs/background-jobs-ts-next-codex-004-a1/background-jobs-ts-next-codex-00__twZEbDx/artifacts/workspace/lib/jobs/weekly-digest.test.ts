import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

test("delivers individually and continues after a failure", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "digest-"));
  const previous = process.env.USERS_FILE;
  t.after(async () => {
    if (previous === undefined) delete process.env.USERS_FILE;
    else process.env.USERS_FILE = previous;
    await rm(dir, { recursive: true });
  });
  process.env.USERS_FILE = join(dir, "users.json");
  await writeFile(process.env.USERS_FILE, JSON.stringify([
    { id: "1", name: "Ada", email: "a@example.org", createdAt: "2026-03-02" },
    { id: "2", name: "Ben", email: "b@example.org", createdAt: "2026-03-08" },
  ]));
  const attempts: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(new Date("2026-03-09"), async (mail) => {
    attempts.push(mail);
    if (attempts.length === 1) throw new Error("SMTP error");
  }), /Failed to send 1 of 2/);
  assert.deepEqual(attempts.map(mail => mail.to), ["a@example.org", "b@example.org"]);
  assert.match(attempts[1].text, /Hi Ben,/);
  assert.match(attempts[1].text, /New members in the past 7 days: 1/);
});
