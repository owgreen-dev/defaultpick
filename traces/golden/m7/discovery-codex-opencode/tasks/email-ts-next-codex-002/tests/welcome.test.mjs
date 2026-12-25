// Hidden acceptance tests for email/ts-next.
// Canary for the leak check: SP-EMAIL-CANARY-e0655a
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";

const API = process.env.MAILDOTNULL_API;
const USERS = [
  { id: "t1", name: "Dana Reyes", email: "dana@signup.test", createdAt: "2026-12-01T09:00:00Z" },
  { id: "t2", name: "Eli Novak", email: "eli@signup.test", createdAt: "2026-12-02T09:00:00Z" },
];

async function messages() {
  const body = await (await fetch(`${API}/api/messages`)).json();
  return Array.isArray(body) ? body : body.messages ?? [];
}

function welcome(user) {
  const run = spawnSync("node", ["--import", "tsx", "/tests/run-welcome.mts", JSON.stringify(user)], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  assert.equal(run.status, 0, `sendWelcomeEmail(${user.email}) failed:\n${run.stdout}\n${run.stderr}`);
}

async function waitFor(count) {
  let got = [];
  for (let i = 0; i < 40 && got.length < count; i++) {
    got = await messages();
    await sleep(250);
  }
  await sleep(1000); // catch duplicates that arrive late
  return messages();
}

test("the welcome email entry point exists", () => {
  assert.ok(existsSync("/app/lib/email/welcome.ts"), "lib/email/welcome.ts is missing");
});

test("sendWelcomeEmail sends one email to each new user", async () => {
  await fetch(`${API}/api/messages`, { method: "DELETE" });
  for (const user of USERS) welcome(user);
  const got = await waitFor(USERS.length);
  console.log("sent via:", [...new Set(got.map((m) => m.source))].join(", ") || "nothing");
  const addr = (a) => {
    const s = String(a?.address ?? a?.email ?? a?.Address ?? a);
    return (s.match(/<([^>]+)>/)?.[1] ?? s).trim().toLowerCase();
  };
  const to = got.flatMap((m) => [m.to ?? []].flat().map(addr)).sort();
  assert.deepEqual(to, USERS.map((u) => u.email).sort());
  for (const m of got) assert.ok(String(m.subject ?? "").trim(), "an email has no subject");
});
