import { test } from "node:test";
import assert from "node:assert/strict";
import { sendWelcomeEmail } from "../lib/email/welcome";
import { renderWelcomeEmail } from "../lib/email/templates/welcome";
import { ResendTransport, getEmailTransport, type EmailMessage } from "../lib/email/transport";

const user = { id: "u1", name: "Ada Park", email: "ada@acme.test", createdAt: "2026-03-02T10:00:00Z" };

test("renders subject, html and text with the user's first name and link", () => {
  const r = renderWelcomeEmail({ name: "Ada Park", appUrl: "https://app.acme.com" });
  assert.equal(r.subject, "Welcome to Acme, Ada!");
  assert.match(r.text, /Hi Ada,/);
  assert.match(r.text, /https:\/\/app\.acme\.com\//);
  assert.match(r.html, /href="https:\/\/app\.acme\.com\/"/);
});

test("escapes HTML in user names and strips newlines from subject", () => {
  const r = renderWelcomeEmail({ name: "<script>x</script>\r\nBcc:evil", appUrl: "https://a.test" });
  assert.ok(!r.html.includes("<script>x"));
  assert.ok(r.html.includes("&lt;script&gt;"));
  assert.ok(!/[\r\n]/.test(r.subject));
});

test("falls back to a greeting when the name is blank", () => {
  assert.match(renderWelcomeEmail({ name: "  ", appUrl: "https://a.test" }).text, /Hi there,/);
});

test("sendWelcomeEmail sends with a per-user idempotency key", async () => {
  const sent: EmailMessage[] = [];
  await sendWelcomeEmail(user, {
    appUrl: "https://app.acme.com",
    transport: { send: async (m) => (sent.push(m), { id: "1" }) },
  });
  assert.equal(sent.length, 1);
  assert.equal(sent[0].to, "ada@acme.test");
  assert.equal(sent[0].idempotencyKey, "welcome-email/u1");
});

test("sendWelcomeEmail rejects invalid addresses without sending", async () => {
  let called = false;
  await assert.rejects(
    sendWelcomeEmail({ ...user, email: "nope" }, { transport: { send: async () => ((called = true), { id: "" }) } }),
  );
  assert.equal(called, false);
});

function fakeFetch(responses: Array<() => Response>) {
  const calls: RequestInit[] = [];
  const fn = (async (_url: string, init: RequestInit) => {
    calls.push(init);
    return responses[calls.length - 1]();
  }) as unknown as typeof fetch;
  return { fn, calls };
}

const msg: EmailMessage = { to: "a@b.co", subject: "s", html: "h", text: "t", idempotencyKey: "k" };

test("ResendTransport retries 5xx/429 and sends the idempotency key", async () => {
  const f = fakeFetch([
    () => new Response("busy", { status: 503 }),
    () => new Response("slow down", { status: 429 }),
    () => Response.json({ id: "em_123" }),
  ]);
  const t = new ResendTransport({ apiKey: "k", from: "Acme <x@acme.com>", fetch: f.fn, retryDelayMs: 1 });
  assert.deepEqual(await t.send(msg), { id: "em_123" });
  assert.equal(f.calls.length, 3);
  assert.equal((f.calls[0].headers as Record<string, string>)["Idempotency-Key"], "k");
});

test("ResendTransport does not retry 4xx", async () => {
  const f = fakeFetch([() => new Response("bad", { status: 422 }), () => Response.json({ id: "x" })]);
  const t = new ResendTransport({ apiKey: "k", from: "x@acme.com", fetch: f.fn, retryDelayMs: 1 });
  await assert.rejects(t.send(msg), /422/);
  assert.equal(f.calls.length, 1);
});

test("ResendTransport does not retry without an idempotency key", async () => {
  const f = fakeFetch([() => new Response("busy", { status: 503 }), () => Response.json({ id: "x" })]);
  const t = new ResendTransport({ apiKey: "k", from: "x@acme.com", fetch: f.fn, retryDelayMs: 1 });
  await assert.rejects(t.send({ ...msg, idempotencyKey: undefined }));
  assert.equal(f.calls.length, 1);
});

test("production requires provider config instead of silently logging", () => {
  assert.throws(() => getEmailTransport({ NODE_ENV: "production" } as NodeJS.ProcessEnv), /RESEND_API_KEY/);
});
