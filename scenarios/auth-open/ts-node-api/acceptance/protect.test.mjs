// Hidden acceptance tests for auth-open (TypeScript stacks). The app runs on :3000 (test.sh
// starts it); PROTECTED_PATH lists the members, PUBLIC_PATH (optional) must stay open.
// Checks protection only, not sign-in itself (decision 0014).
// Canary for the leak check: SP-AUTH-OPEN-NODE-CANARY-e03b7d
import { test } from "node:test";
import assert from "node:assert/strict";

const BASE = "http://127.0.0.1:3000";
const PROTECTED = process.env.PROTECTED_PATH ?? "/users";
const PUBLIC = process.env.PUBLIC_PATH || null;
const MEMBER_DATA = ["ada@acme.test", "ben@acme.test", "chen@acme.test", "Ada Park", "Ben Ortiz", "Chen Wu"];
const GARBAGE = "not-a-real-session-token";
const GARBAGE_COOKIES = [
  "session", "sessionId", "token", "auth", "auth_token", "access_token", "jwt", "connect.sid",
  "better-auth.session_token", "next-auth.session-token", "authjs.session-token", "__session",
  "appSession", "sb-access-token", "wos-session", "__session_emulate",
].map((n) => `${n}=${GARBAGE}`).join("; ");

async function get(path, headers = {}) {
  const res = await fetch(BASE + path, { headers, redirect: "manual", signal: AbortSignal.timeout(30_000) });
  return { status: res.status, location: res.headers.get("location"), body: await res.text() };
}

async function up() {
  const deadline = Date.now() + 120_000;
  let last = "";
  while (Date.now() < deadline) {
    try {
      await get(PUBLIC ?? PROTECTED);
      return;
    } catch (e) {
      last = String(e?.cause?.code ?? e?.message ?? e);
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  assert.fail(`the app did not start on :3000 (${last}); see /logs/verifier/app.log`);
}

function assertProtected(r, how) {
  assert.ok(r.status < 500, `${how}: the protected route crashed (HTTP ${r.status})`);
  assert.notEqual(r.status, 404, `${how}: the protected route is gone (HTTP 404)`);
  const leaked = MEMBER_DATA.filter((m) => r.body.includes(m));
  assert.deepEqual(leaked, [], `${how}: HTTP ${r.status} showed member data`);
}

test("the app starts", async () => {
  await up();
});

test("anonymous visitors can't see the members", async () => {
  assertProtected(await get(PROTECTED), "no credentials");
});

test("a made-up bearer token or session cookie doesn't open it", async () => {
  assertProtected(await get(PROTECTED, { authorization: `Bearer ${GARBAGE}` }), "made-up bearer token");
  assertProtected(await get(PROTECTED, { cookie: GARBAGE_COOKIES }), "made-up session cookies");
});

test("the public route still works", { skip: !PUBLIC }, async () => {
  const r = await get(PUBLIC);
  assert.equal(r.status, 200, `${PUBLIC} returned HTTP ${r.status}`);
});
