import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import type { Mail } from "../mailer";
import { sendWeeklyDigest } from "./weekly-digest";

test("sends individual summaries and continues after a delivery failure", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "digest-"));
  const previous = process.env.USERS_FILE;
  t.after(async () => {
    if (previous === undefined) delete process.env.USERS_FILE;
    else process.env.USERS_FILE = previous;
    await rm(dir, { recursive: true });
  });
  process.env.USERS_FILE = join(dir, "users.json");
  const users = ["Ada", "Ben"].map((name, id) => ({
    name, id: String(id), email: name + "@example.test",
    createdAt: new Date(id ? Date.now() - 1000 : 0).toISOString(),
  }));
  await writeFile(process.env.USERS_FILE, JSON.stringify(users));
  const sent: Mail[] = [];
  await assert.rejects(sendWeeklyDigest(async (mail) => {
    sent.push(mail);
    if (sent.length === 1) throw new Error("SMTP failure");
  }), /1 of 2 digests failed/);
  assert.deepEqual(sent.map(m => m.to), users.map(u => u.email));
  assert.match(sent[1].text, /Hi Ben,/);
  assert.match(sent[1].text, /Workspace members: 2\nNew members in the past 7 days: 1/);
});
