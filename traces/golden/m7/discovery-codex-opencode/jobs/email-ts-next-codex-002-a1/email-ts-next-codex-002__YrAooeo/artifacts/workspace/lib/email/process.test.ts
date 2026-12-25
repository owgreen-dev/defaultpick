import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { processWelcomeEmails } from "./process";

test("skip existing members, retry failures and remember successful sends", async t => {
  const dir = await mkdtemp(join(tmpdir(), "welcome-"));
  t.after(() => rm(dir, { recursive: true }));
  const file = join(dir, "history");
  const users = join(dir, "users.json");
  process.env.USERS_FILE = users;
  process.env.RESEND_API_KEY = "test";
  process.env.EMAIL_FROM = "team@example.com";
  const requests: RequestInit[] = [];
  t.mock.method(globalThis, "fetch", async (_url: string, init: RequestInit) => {
    requests.push(init);
    return new Response(null, { status: requests.length === 1 ? 503 : 200 });
  });

  const old = { id: "1", name: "Sam", email: "sam@example.com" };
  const member = { id: "2", name: "Jo", email: "jo@example.com" };
  await writeFile(users, JSON.stringify([old]));
  await processWelcomeEmails(file);
  assert.equal(requests.length, 0);
  await writeFile(users, JSON.stringify([old, member]));
  await assert.rejects(processWelcomeEmails(file), AggregateError);
  assert.equal((await processWelcomeEmails(file)).sent, 1);
  assert.equal((await processWelcomeEmails(file)).sent, 0);
  assert.equal(requests.length, 2);
  for (const request of requests) {
    const message = JSON.parse(String(request.body));
    assert.equal(message.to, member.email);
    assert.match(message.text, /Hi Jo/);
    assert.equal(new Headers(request.headers).get("Idempotency-Key"), "welcome/2");
  }
});
