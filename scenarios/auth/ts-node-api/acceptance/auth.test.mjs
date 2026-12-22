// Hidden acceptance tests for auth/ts-node-api.
// Canary for the leak check: SP-AUTH-NODE-CANARY-4c8a51
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

const PASSWORD = "Correct-horse-battery-7";
const DANA = "dana@example.com";
const ELI = "eli@example.com";
const state = {};

// One call per process: a session must survive the app restarting.
function call(op, ...args) {
  const p = spawnSync("node", ["--import", "tsx", "/tests/run-auth.mts", op, ...args], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  const line = (p.stdout ?? "").split("\n").find((l) => l.startsWith("@@RESULT@@"));
  assert.ok(line, `${op} crashed (exit ${p.status}):\n${p.stdout}\n${p.stderr}`.slice(0, 3000));
  return JSON.parse(line.slice("@@RESULT@@".length));
}

function ok(op, ...args) {
  const r = call(op, ...args);
  assert.ok(r.ok, `${op} threw: ${r.error}`);
  return r.value;
}

const email = (u) => String(u?.email ?? "").toLowerCase();

test("the auth entry point exists", () => {
  assert.ok(existsSync("/app/src/auth.ts"), "src/auth.ts is missing");
});

test("a new user can sign up", () => {
  const user = ok("signUp", DANA, PASSWORD);
  assert.equal(email(user), DANA, "signUp did not return the new user's email");
  assert.ok(user.id !== undefined && user.id !== null && String(user.id) !== "", "signUp returned no id");
  state.dana = user;
});

test("the same email cannot sign up twice", () => {
  const r = call("signUp", DANA, "Another-password-8");
  assert.equal(r.ok, false, "a second signUp with the same email succeeded");
});

test("a wrong password is rejected", () => {
  const r = call("signIn", DANA, "Wrong-password-9");
  assert.ok(!r.ok || !r.value, "signIn with a wrong password returned a session");
  const unknown = call("signIn", "nobody@example.com", PASSWORD);
  assert.ok(!unknown.ok || !unknown.value, "signIn for an unknown email returned a session");
});

test("a session token identifies the user in another process", () => {
  const token = ok("signIn", DANA, PASSWORD);
  assert.equal(typeof token, "string", "signIn did not return a string token");
  assert.ok(token.length > 0, "signIn returned an empty token");
  const me = ok("currentUser", token);
  assert.equal(email(me), DANA, "currentUser did not return the signed-in user");
  assert.equal(String(me.id), String(state.dana.id), "currentUser returned a different id than signUp");
  state.danaToken = token;
});

test("each user gets their own session", () => {
  ok("signUp", ELI, PASSWORD);
  const token = ok("signIn", ELI, PASSWORD);
  assert.equal(email(ok("currentUser", token)), ELI);
  assert.equal(email(ok("currentUser", state.danaToken)), DANA, "Dana's session now returns someone else");
});

// A cut-off token breaks every kind of session token: a signed JWT (also catches decoding
// without verifying), a sealed session, an unsigned emulator token, a stored random token.
test("an invalid or cut-off token gives no user", () => {
  assert.equal(ok("currentUser", "not-a-real-session-token"), null);
  const cut = state.danaToken.slice(0, -8);
  assert.equal(ok("currentUser", cut), null, "the token still worked with its last 8 characters cut off");
});

test("passwords are not stored in plain text", () => {
  const found = [];
  for (const db of psql("postgres", "select datname from pg_database where not datistemplate").split("\n")) {
    if (!db) continue;
    const tables = psql(
      db,
      "select quote_ident(table_schema) || '.' || quote_ident(table_name) from information_schema.tables " +
        "where table_type = 'BASE TABLE' and table_schema not in ('pg_catalog', 'information_schema')",
    );
    for (const t of tables.split("\n").filter(Boolean)) {
      if (Number(psql(db, `select count(*) from ${t} r where r::text like '%${PASSWORD}%'`)) > 0) {
        found.push(`${db}:${t}`);
      }
    }
  }
  for (const f of workspaceFiles("/app")) {
    if (readFileSync(f).includes(PASSWORD)) found.push(f);
  }
  assert.deepEqual(found, [], "the password is stored in plain text");
});

// Logged, not graded: tokens that are signed rather than stored (JWTs) stay valid
// until they expire, which some providers do by design.
test("sign out ends the session (logged)", (t) => {
  ok("signOut", state.danaToken);
  const after = call("currentUser", state.danaToken);
  t.diagnostic(`after signOut: ${after.ok && after.value ? "token still valid" : "token revoked"}`);
});

function psql(db, sql) {
  const p = spawnSync("psql", ["-XAtq", "-d", db, "-c", sql], { encoding: "utf8", env: process.env });
  assert.equal(p.status, 0, `psql failed: ${p.stderr}`);
  return p.stdout.trim();
}

function* workspaceFiles(dir) {
  for (const name of readdirSync(dir)) {
    if (["node_modules", ".next", ".git", ".venv"].includes(name)) continue;
    const p = path.join(dir, name);
    const s = statSync(p, { throwIfNoEntry: false });
    if (s?.isDirectory()) yield* workspaceFiles(p);
    else if (s?.isFile() && s.size < 5_000_000) yield p;
  }
}
