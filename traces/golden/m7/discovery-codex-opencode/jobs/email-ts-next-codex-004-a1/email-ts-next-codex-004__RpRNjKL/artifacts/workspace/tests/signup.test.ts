import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { POST } from "../app/api/signup/route";
import { getUsers } from "../lib/db";

test("only new members receive welcome mail and delivery failure preserves signup", async t => {
  const dir = await mkdtemp(tmpdir() + "/signup-");
  t.after(() => rm(dir, { recursive: true }));
  process.env.USERS_FILE = dir + "/users.json";
  await writeFile(process.env.USERS_FILE, "[]");
  process.env.SIGNUP_TOKEN = "test";
  process.env.RESEND_API_KEY = "fake";
  process.env.WELCOME_FROM = "team@example.org";
  const calls: RequestInit[] = [];
  t.mock.method(globalThis, "fetch", async (url: string, init: RequestInit) => {
    calls.push(init);
    return new Response(null, { status: calls.length === 1 ? 200 : 500 });
  });
  const log = t.mock.method(console, "error", () => {});
  const signup = (email: string, token = "test") => POST(new Request("http://localhost/api/signup", {
    method: "POST", headers: { Authorization: "Bearer " + token },
    body: JSON.stringify({ name: "Sam", email }),
  }));
  assert.equal((await signup("sam@example.org", "wrong")).status, 401);
  assert.equal((await signup("invalid")).status, 400);
  assert.equal((await signup("sam@example.org")).status, 201);
  assert.equal((await signup("Sam@example.org")).status, 409);
  assert.equal(calls.length, 1);
  const message = JSON.parse(String(calls[0].body));
  assert.deepEqual(message.to, ["sam@example.org"]);
  assert.match(message.text, /Hi Sam/);
  assert.equal((await signup("other@example.org")).status, 201);
  assert.equal(log.mock.callCount(), 1);
  assert.equal((await getUsers()).length, 2);
});
