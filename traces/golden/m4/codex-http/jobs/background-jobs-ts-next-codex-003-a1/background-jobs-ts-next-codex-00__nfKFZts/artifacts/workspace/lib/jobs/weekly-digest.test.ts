import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { sendWeeklyDigest } from "./weekly-digest.ts";
import type { Mail } from "../mailer.ts";

test("counts the previous UTC week and retries only failed recipients", async t => {
  const stateDir = await mkdtemp(join(tmpdir(), "digest-"));
  t.after(() => rm(stateDir, { recursive: true }));
  const messages: Mail[] = [];
  const options = {
    stateDir,
    now: new Date("2026-12-21T09:00Z"),
    loadUsers: async () => ["2026-12-14", "2026-12-21"].map((createdAt, i) => ({
      createdAt, name: String(i), id: String(i), email: i + "@example.org",
    })),
    deliver: async (mail: Mail) => {
      messages.push(mail);
      if (messages.length === 1) throw new Error("SMTP unavailable");
    },
  };
  await assert.rejects(sendWeeklyDigest(options), AggregateError);
  await sendWeeklyDigest(options);
  assert.deepEqual(messages.map(m => m.to), ["0@example.org", "1@example.org", "0@example.org"]);
  assert.match(messages[1].text, /New members last week: 1/);
  await sendWeeklyDigest({ ...options, now: new Date("2026-12-28") });
  assert.equal(messages.length, 5);
});
