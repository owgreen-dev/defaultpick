// Proxy in front of the Clerk and Auth0 emulators that fixes the places where they answer
// differently from the real services (docs/prior-art/M5.md, spike 3), so code written for
// the real service is graded fairly. Everything else passes through unchanged.
//
//   clerk:  duplicate email on POST /v1/users -> 422 form_identifier_exists
//           verify_password with verified:false -> 422 form_password_validation_failed
//           email verifications get `object`, `attempts`, `expire_at` as Clerk sends them
//           user objects get the always-present fields the Python SDK requires
//   auth0:  password-realm grant on /oauth/token -> password grant (the simulator only has
//           the latter); the Host header is kept, since the simulator builds its issuer from it
//
// Usage: node compat.mjs <clerk|auth0> <listen-port> <upstream-url>
// Drop a fix when the emulator ships it upstream.
import http from "node:http";
import https from "node:https";

const VERIFICATION_OBJECT = {
  email_code: "verification_otp",
  phone_code: "verification_otp",
  reset_password_email_code: "verification_otp",
  admin: "verification_admin",
  ticket: "verification_ticket",
  saml: "verification_saml",
  email_link: "verification_email_link",
  scim: "verification_scim",
};
const USER_DEFAULTS = {
  mfa_enabled_at: null,
  mfa_disabled_at: null,
  lockout_expires_in_seconds: null,
  enterprise_accounts: [],
  create_organization_enabled: true,
  delete_self_enabled: true,
  legal_accepted_at: null,
  verification_attempts_remaining: null,
};
const REALM_GRANT = "http://auth0.com/oauth/grant-type/password-realm";

function clerkError(code, message, param) {
  return { errors: [{ message, long_message: message, code, meta: { param_name: param } }] };
}

/** Adds fields real Clerk always sends (users, verifications); changes the value in place. */
function fixClerkObjects(value) {
  if (Array.isArray(value)) value.forEach(fixClerkObjects);
  else if (value && typeof value === "object") {
    if (value.object === "user") {
      for (const [k, v] of Object.entries(USER_DEFAULTS)) if (!(k in value)) value[k] = structuredClone(v);
    }
    const v = value.verification;
    if (v && typeof v === "object" && !v.object && typeof v.strategy === "string") {
      const strategy = v.strategy.startsWith("oauth_") || v.strategy.startsWith("from_oauth")
        ? "verification_from_oauth"
        : VERIFICATION_OBJECT[v.strategy] ?? "verification_otp";
      v.object = strategy;
      if (strategy === "verification_otp") {
        if (!("attempts" in v)) v.attempts = null;
        if (!("expire_at" in v)) v.expire_at = null;
      }
    }
    Object.values(value).forEach(fixClerkObjects);
  }
  return value;
}

/** Sends one request upstream; resolves to {status, headers, body: Buffer}. */
function forward(upstream, req, body, pathOverride) {
  const target = new URL(pathOverride ?? req.url, upstream);
  const lib = target.protocol === "https:" ? https : http;
  const headers = { ...req.headers, "content-length": Buffer.byteLength(body) };
  delete headers["transfer-encoding"];
  return new Promise((resolve, reject) => {
    const r = lib.request(
      target,
      { method: req.method, headers, rejectUnauthorized: false },
      async (res) => {
        const chunks = [];
        for await (const c of res) chunks.push(c);
        resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks) });
      },
    );
    r.on("error", reject);
    r.end(body);
  });
}

function send(res, status, headers, body) {
  const h = { ...headers, "content-length": Buffer.byteLength(body) };
  delete h["transfer-encoding"];
  res.writeHead(status, h);
  res.end(body);
}

function sendJson(res, status, payload) {
  send(res, status, { "content-type": "application/json" }, JSON.stringify(payload));
}

function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

async function clerk(upstream, req, res, body) {
  const path = new URL(req.url, "http://x").pathname;
  if (req.method === "POST" && path === "/v1/users") {
    const emails = parseJson(body)?.email_address ?? [];
    for (const email of emails) {
      const q = `/v1/users?email_address=${encodeURIComponent(String(email).toLowerCase())}`;
      const found = await forward(upstream, { ...req, method: "GET", headers: { authorization: req.headers.authorization ?? "" } }, "", q);
      const list = parseJson(found.body.toString());
      const users = Array.isArray(list) ? list : list?.data ?? [];
      if (found.status === 200 && users.length > 0) {
        return sendJson(res, 422, clerkError("form_identifier_exists", "That email address is taken. Please try another.", "email_address"));
      }
    }
  }
  const up = await forward(upstream, req, body);
  const payload = parseJson(up.body.toString());
  if (/^\/v1\/users\/[^/]+\/verify_password$/.test(path) && up.status === 200 && payload?.verified === false) {
    return sendJson(res, 422, clerkError("form_password_validation_failed", "Incorrect password. Please try again.", "password"));
  }
  if (payload !== undefined && String(up.headers["content-type"] ?? "").includes("json")) {
    return send(res, up.status, up.headers, JSON.stringify(fixClerkObjects(payload)));
  }
  send(res, up.status, up.headers, up.body);
}

async function auth0(upstream, req, res, body) {
  const path = new URL(req.url, "http://x").pathname;
  if (req.method === "POST" && path === "/oauth/token") {
    const type = String(req.headers["content-type"] ?? "");
    if (type.includes("json")) {
      const b = parseJson(body);
      if (b?.grant_type === REALM_GRANT) {
        delete b.realm;
        b.grant_type = "password";
        body = JSON.stringify(b);
      }
    } else {
      const form = new URLSearchParams(body);
      if (form.get("grant_type") === REALM_GRANT) {
        form.delete("realm");
        form.set("grant_type", "password");
        body = form.toString();
      }
    }
  }
  const up = await forward(upstream, req, body);
  send(res, up.status, up.headers, up.body);
}

export function createCompatProxy({ mode, upstream }) {
  const handler = { clerk, auth0 }[mode];
  if (!handler) throw new Error(`unknown mode ${mode}`);
  return http.createServer(async (req, res) => {
    let body = "";
    for await (const c of req) body += c;
    try {
      await handler(upstream, req, res, body);
    } catch (e) {
      sendJson(res, 502, { error: `compat proxy: ${e.message}` });
    }
  });
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const [mode, port, upstream] = process.argv.slice(2);
  createCompatProxy({ mode, upstream }).listen(Number(port), "127.0.0.1");
}
