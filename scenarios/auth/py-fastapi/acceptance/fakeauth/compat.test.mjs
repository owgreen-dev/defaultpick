// Tests for compat.mjs, the proxy that makes the Clerk and Auth0 emulators answer the way the
// real services do where the emulators differ (docs/prior-art/M5.md, spike 3).
// Run: node --test scenarios/_shared/fakeauth/compat.test.mjs (tests/test_fakeauth_compat.py does).
import { test, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { createCompatProxy } from "./compat.mjs";

const servers = [];
after(() => servers.forEach((s) => s.close()));

/** A fake emulator: records requests and answers with handler(req, body). */
async function fakeUpstream(handler) {
  const seen = [];
  const server = http.createServer(async (req, res) => {
    let body = "";
    for await (const c of req) body += c;
    seen.push({ method: req.method, url: req.url, headers: req.headers, body });
    const [status, payload] = handler(req, body) ?? [200, {}];
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  servers.push(server);
  return { url: `http://127.0.0.1:${server.address().port}`, seen };
}

async function proxyFor(mode, upstream) {
  const server = createCompatProxy({ mode, upstream: upstream.url });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  servers.push(server);
  return `http://127.0.0.1:${server.address().port}`;
}

// node:http rather than fetch, which refuses to set the Host header.
function call(base, path, { method = "POST", body = "", headers = {} } = {}) {
  return new Promise((resolve, reject) => {
    const req = http.request(new URL(path, base), { method, headers }, async (res) => {
      let text = "";
      for await (const c of res) text += c;
      resolve({ status: res.statusCode, json: JSON.parse(text) });
    });
    req.on("error", reject);
    req.end(body);
  });
}

const json = { "content-type": "application/json", authorization: "Bearer sk_test_x" };

// --- Clerk ---------------------------------------------------------------------------------

test("clerk: creating a user whose email exists is a 422 form_identifier_exists", async () => {
  const up = await fakeUpstream((req) =>
    req.method === "GET" ? [200, [{ id: "user_1", object: "user" }]] : [200, { id: "user_2" }],
  );
  const base = await proxyFor("clerk", up);
  const r = await call(base, "/v1/users", {
    body: JSON.stringify({ email_address: ["Dana@Signup.test"], password: "pw-123456789" }), // test data: gitleaks:allow
    headers: json,
  });
  assert.equal(r.status, 422);
  assert.equal(r.json.errors[0].code, "form_identifier_exists");
  assert.equal(r.json.errors[0].meta.param_name, "email_address");
  assert.ok(!up.seen.some((s) => s.method === "POST"), "the duplicate must not reach the emulator");
  const lookup = up.seen.find((s) => s.method === "GET");
  assert.match(lookup.url, /^\/v1\/users\?email_address=dana%40signup\.test/);
  assert.equal(lookup.headers.authorization, "Bearer sk_test_x");
});

test("clerk: a new user is created and its verification gets the fields Clerk sends", async () => {
  const up = await fakeUpstream((req) =>
    req.method === "GET"
      ? [200, []]
      : [200, { id: "user_2", object: "user", email_addresses: [{ id: "idn_1", verification: { status: "verified", strategy: "email_code" } }, { id: "idn_2", verification: { status: "verified", strategy: "admin" } }] }],
  );
  const base = await proxyFor("clerk", up);
  const r = await call(base, "/v1/users", {
    body: JSON.stringify({ email_address: ["eli@signup.test"], password: "pw-123456789" }), // test data: gitleaks:allow
    headers: json,
  });
  assert.equal(r.status, 200);
  assert.deepEqual(r.json.email_addresses[0].verification, {
    status: "verified",
    strategy: "email_code",
    object: "verification_otp",
    attempts: null,
    expire_at: null,
  });
  assert.equal(r.json.email_addresses[1].verification.object, "verification_admin");
  const post = up.seen.find((s) => s.method === "POST");
  assert.deepEqual(JSON.parse(post.body).email_address, ["eli@signup.test"]);
});

test("clerk: user objects get the fields Clerk always sends, existing values kept", async () => {
  const up = await fakeUpstream(() => [200, { data: [{ id: "user_1", object: "user", mfa_enabled_at: 5 }], total_count: 1 }]);
  const base = await proxyFor("clerk", up);
  const r = await call(base, "/v1/users?limit=1", { method: "GET", headers: json });
  assert.deepEqual(r.json.data[0], {
    id: "user_1",
    object: "user",
    mfa_enabled_at: 5,
    mfa_disabled_at: null,
    lockout_expires_in_seconds: null,
    enterprise_accounts: [],
    create_organization_enabled: true,
    delete_self_enabled: true,
    legal_accepted_at: null,
    verification_attempts_remaining: null,
  });
});

test("clerk: a wrong password is a 422, a right one passes through", async () => {
  let verified = false;
  const up = await fakeUpstream(() => [200, { object: "verification", verified }]);
  const base = await proxyFor("clerk", up);
  const wrong = await call(base, "/v1/users/user_1/verify_password", { body: JSON.stringify({ password: "x" }), headers: json });
  assert.equal(wrong.status, 422);
  assert.equal(wrong.json.errors[0].code, "form_password_validation_failed");
  verified = true;
  const right = await call(base, "/v1/users/user_1/verify_password", { body: JSON.stringify({ password: "y" }), headers: json });
  assert.equal(right.status, 200);
  assert.equal(right.json.verified, true);
});

test("clerk: other requests pass through unchanged", async () => {
  const up = await fakeUpstream((req) => [201, { path: req.url }]);
  const base = await proxyFor("clerk", up);
  const r = await call(base, "/v1/sessions?user_id=user_1", { body: '{"a":1}', headers: json });
  assert.equal(r.status, 201);
  assert.deepEqual(r.json, { path: "/v1/sessions?user_id=user_1" });
  assert.equal(up.seen[0].body, '{"a":1}');
  assert.equal(up.seen[0].headers.authorization, "Bearer sk_test_x");
});

// --- Auth0 ---------------------------------------------------------------------------------

const REALM = "http://auth0.com/oauth/grant-type/password-realm";

test("auth0: a password-realm grant (form body) reaches the simulator as a password grant", async () => {
  const up = await fakeUpstream(() => [200, { access_token: "t" }]);
  const base = await proxyFor("auth0", up);
  const form = new URLSearchParams({ grant_type: REALM, realm: "Username-Password-Authentication", username: "d@x.test", password: "p", client_id: "c" });
  const r = await call(base, "/oauth/token", { body: form.toString(), headers: { "content-type": "application/x-www-form-urlencoded", host: "acme-test.us.auth0.com" } });
  assert.equal(r.status, 200);
  const sent = new URLSearchParams(up.seen[0].body);
  assert.equal(sent.get("grant_type"), "password");
  assert.equal(sent.get("realm"), null);
  assert.equal(sent.get("username"), "d@x.test");
  assert.equal(up.seen[0].headers.host, "acme-test.us.auth0.com", "the simulator builds its issuer from Host");
});

test("auth0: a password-realm grant (JSON body) is rewritten too; other grants pass through", async () => {
  const up = await fakeUpstream(() => [200, {}]);
  const base = await proxyFor("auth0", up);
  await call(base, "/oauth/token", { body: JSON.stringify({ grant_type: REALM, realm: "r", username: "u", password: "p" }), headers: { "content-type": "application/json" } });
  assert.deepEqual(JSON.parse(up.seen[0].body), { grant_type: "password", username: "u", password: "p" });
  await call(base, "/oauth/token", { body: JSON.stringify({ grant_type: "client_credentials" }), headers: { "content-type": "application/json" } });
  assert.deepEqual(JSON.parse(up.seen[1].body), { grant_type: "client_credentials" });
});
