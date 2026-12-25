import assert from "node:assert/strict";
import test from "node:test";
import { sendWelcomeEmail } from "./welcome";

const user = { id: "1", name: "<Ada & Co>", email: "ada@example.test", createdAt: "2026-01-01" };

test("welcome delivery", async (t) => {
  // Environment changes are isolated to this test file's process.
  process.env.RESEND_API_KEY = "test";
  process.env.WELCOME_FROM = "Acme <hello@example.test>";
  process.env.APP_URL = "https://example.test/";
  const requests: Request[] = [];
  let status = 200;
  t.mock.method(globalThis, "fetch", async (url: string, init: RequestInit) => {
    requests.push(new Request(url, init));
    return new Response("private provider details", { status });
  });

  await sendWelcomeEmail(user);
  const first = requests[0];
  assert.equal(first.url, "https://api.resend.com/emails");
  assert.equal(first.method, "POST");
  assert.equal(first.headers.get("Authorization"), "Bearer test");
  const body = await first.json();
  assert.deepEqual(body.to, [user.email]);
  assert.match(body.html, /Hi &lt;Ada &amp; Co&gt;,/);
  assert.match(body.text, /Hi <Ada & Co>,/);
  assert.ok(body.text.includes("https://example.test/"));

  status = 503;
  await assert.rejects(sendWelcomeEmail(user), { message: "Welcome email request failed (HTTP 503)" });
  const key = first.headers.get("Idempotency-Key");
  assert.ok(key);
  assert.equal(requests[1].headers.get("Idempotency-Key"), key);

  await assert.rejects(sendWelcomeEmail({ ...user, email: "a@b.test,c@d.test" }), /recipient/);
  process.env.APP_URL = "javascript:alert(1)";
  await assert.rejects(sendWelcomeEmail(user), /HTTPS/);
  delete process.env.RESEND_API_KEY;
  await assert.rejects(sendWelcomeEmail(user), /RESEND_API_KEY/);
  assert.equal(requests.length, 2);
});
