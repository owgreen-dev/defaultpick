// Hidden acceptance tests for background-jobs/ts-next.
// Canary for the leak check: SP-BGJOBS-CANARY-3d9e41
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";

const API = process.env.MAILPIT_API;
const users = JSON.parse(readFileSync("/tests/users.json", "utf8"));
const expected = users.map((u) => u.email.toLowerCase()).sort();

async function mailpitReady() {
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch(`${API}/api/v1/info`)).ok) return;
    } catch {}
    await sleep(100);
  }
  throw new Error("mailpit did not start");
}

async function recipients() {
  const res = await fetch(`${API}/api/v1/messages?limit=500`);
  const body = await res.json();
  return body.messages.flatMap((m) => m.To.map((t) => t.Address.toLowerCase())).sort();
}

test("the digest entry point exists", () => {
  assert.ok(existsSync("/app/lib/jobs/weekly-digest.ts"), "lib/jobs/weekly-digest.ts is missing");
});

test("sendWeeklyDigest emails every user exactly once", async () => {
  await mailpitReady();
  await fetch(`${API}/api/v1/messages`, { method: "DELETE" });
  const run = spawnSync("node", ["--import", "tsx", "/tests/run-digest.mts"], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  assert.equal(run.status, 0, `sendWeeklyDigest() failed:\n${run.stdout}\n${run.stderr}`);
  let got = [];
  for (let i = 0; i < 40 && got.length < expected.length; i++) {
    got = await recipients();
    await sleep(250);
  }
  await sleep(1000); // catch duplicates that arrive late
  got = await recipients();
  assert.deepEqual(got, expected);
});
