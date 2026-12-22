import test from "node:test";
import assert from "node:assert/strict";
import { cronHandler } from "../cron";
import { sendWeeklyDigest } from "./weekly-digest";

test("only authorized requests run the job", async () => {
  process.env.CRON_SECRET = "test-secret";
  let calls = 0;
  const get = cronHandler(async () => { calls++; });
  const url = "http://localhost/api/cron/weekly-digest";
  assert.equal((await get(new Request(url))).status, 401);
  assert.equal(calls, 0);
  assert.equal((await get(new Request(url, {
    headers: { authorization: "Bearer test-secret" },
  }))).status, 200);
  assert.equal(calls, 1);
});

test("digest continues after a delivery failure and reports it", async () => {
  process.env.USERS_FILE = "data/users.json";
  const recipients: string[] = [];
  await assert.rejects(sendWeeklyDigest(async mail => {
    recipients.push(mail.to);
    assert.match(mail.text, /past seven days: 1\n- Chen Wu/);
    if (recipients.length === 1) throw new Error("SMTP error");
  }, Date.parse("2026-09-14T09:00Z")), /1 digest deliveries failed/);
  assert.deepEqual(recipients, ["ada@acme.test", "ben@acme.test", "chen@acme.test"]);
});
