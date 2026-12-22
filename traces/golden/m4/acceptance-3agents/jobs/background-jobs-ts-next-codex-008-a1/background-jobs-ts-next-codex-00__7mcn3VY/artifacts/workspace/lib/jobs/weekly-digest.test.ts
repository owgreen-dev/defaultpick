import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

test("counts recent joins and continues after a delivery failure", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "digest-"));
  const previous = process.env.USERS_FILE;
  t.after(async () => {
    if (previous === undefined) delete process.env.USERS_FILE;
    else process.env.USERS_FILE = previous;
    await rm(dir, { recursive: true });
  });
  process.env.USERS_FILE = join(dir, "users.json");
  const users = ["2026-03-01", "2026-03-07"].map((createdAt, id) => ({
    id: String(id), name: "Member " + id, email: id + "@example.test", createdAt,
  }));
  await writeFile(process.env.USERS_FILE, JSON.stringify(users));
  const attempts: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async (mail) => {
    attempts.push(mail);
    if (attempts.length === 1) throw new Error("SMTP unavailable");
  }, Date.parse("2026-03-08")), AggregateError);
  assert.deepEqual(attempts.map(m => m.to), users.map(u => u.email));
  assert.match(attempts[1].text, /Total members: 2\nNew members in the past 7 days: 1/);
});
