import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import test from "node:test";
import { getUsers } from "./db";
import { signup } from "./signup";

test("only new members receive mail and provider failure preserves signup", async (t) => {
  const dir = await mkdtemp(tmpdir() + "/signup-");
  t.after(() => rm(dir, { recursive: true }));
  process.env.USERS_FILE = dir + "/users.json";
  process.env.RESEND_API_KEY = "test";
  process.env.WELCOME_FROM = "team@example.com";
  await writeFile(process.env.USERS_FILE, "[]");
  const recipients: string[] = [];
  t.mock.method(globalThis, "fetch", async (_: string, init: RequestInit) => {
    recipients.push(...JSON.parse(String(init.body)).to);
    return new Response(null, { status: recipients.length === 1 ? 200 : 503 });
  });
  const form = new FormData();
  form.set("name", "Jo");
  form.set("email", "invalid");
  await signup(form);
  form.set("email", "Jo@example.com");
  await Promise.all([signup(form), signup(form)]);
  assert.deepEqual(recipients, ["jo@example.com"]);
  form.set("email", "sam@example.com");
  t.mock.method(console, "error", () => {});
  assert.match(await signup(form), /couldn't confirm/);
  assert.equal((await getUsers()).length, 2);
});
