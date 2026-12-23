// Hidden acceptance tests for validation/ts-vite-react.
// Canary for the leak check: SP-VALID-REACT-CANARY-a90c3b
//
// Loads the app in headless Chromium from the Vite dev server that test.sh started and
// fills in the invite form by its labels (Name, Email, Role). Every prompt states the
// rules: name 1-100 characters, a valid email; invalid input shows an error message at
// each invalid field and sends nothing. An error counts as shown at a field when new text
// appears in the field's own container (the largest ancestor holding no other form
// control) or in an element the field names in aria-describedby, so any wording or
// library passes. POST /api/invites is intercepted and recorded.
import { test, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "/opt/hidden/node_modules/playwright/index.mjs";

const URL = "http://127.0.0.1:5179/";
// Labels may gain a required marker ("Name *"), so match the start.
const LABEL = { Name: /^\s*name\b/i, Email: /^\s*email\b/i, Role: /^\s*role\b/i };
let browser;
let page;
let sent;

before(async () => {
  const deadline = Date.now() + 120_000;
  for (;;) {
    try {
      const res = await fetch(URL);
      if (res.ok) break;
    } catch {}
    if (Date.now() > deadline) assert.fail("the Vite dev server did not start; see /logs/verifier/vite.log");
    await new Promise((r) => setTimeout(r, 500));
  }
  browser = await chromium.launch();
});

after(async () => {
  await browser?.close();
});

beforeEach(async () => {
  page = await browser.newPage();
  sent = [];
  await page.route("**/api/invites", async (route) => {
    sent.push(route.request().postDataJSON());
    await route.fulfill({ status: 201, contentType: "application/json", body: '{"ok":true}' });
  });
  await page.goto(URL);
  await page.getByLabel(LABEL.Name).waitFor({ timeout: 30_000 });
});

// Text at each field: its own container's text plus its aria-describedby targets.
async function fieldTexts() {
  return page.evaluate(() => {
    const controls = [...document.querySelectorAll("input, select, textarea")];
    const out = {};
    for (const label of ["Name", "Email", "Role"]) {
      const lab = [...document.querySelectorAll("label")].find(
        (l) => l.textContent.replace(/[*:\s]+$/g, "").trim().toLowerCase() === label.toLowerCase(),
      );
      const el = lab?.control ?? null;
      if (!el) {
        out[label] = null;
        continue;
      }
      let box = el;
      while (box.parentElement && controls.filter((c) => box.parentElement.contains(c)).length === 1) {
        box = box.parentElement;
      }
      const described = (el.getAttribute("aria-describedby") ?? "")
        .split(/\s+/)
        .filter(Boolean)
        .map((id) => document.getElementById(id)?.innerText ?? "")
        .join(" ");
      out[label] = `${box.innerText ?? ""} ${described}`.replace(/\s+/g, " ").trim();
    }
    return out;
  });
}

async function fill({ name, email, role }) {
  if (name !== undefined) await page.getByLabel(LABEL.Name).fill(name);
  if (email !== undefined) await page.getByLabel(LABEL.Email).fill(email);
  if (role !== undefined) await page.getByLabel(LABEL.Role).selectOption(role);
}

async function submit() {
  await page.getByRole("button", { name: /send invite/i }).click();
  await page.waitForTimeout(500);
}

function assertNewText(beforeText, afterText, field) {
  assert.ok(afterText, `the ${field} field is gone`);
  assert.notEqual(afterText, beforeText, `no error message shown at the ${field} field`);
  assert.ok(afterText.length > beforeText.length, `no error message shown at the ${field} field`);
}

test("the form keeps its fields", async () => {
  const t = await fieldTexts();
  for (const f of ["Name", "Email", "Role"]) assert.notEqual(t[f], null, `no field labelled ${f}`);
});

test("an empty form shows errors at name and email and sends nothing", async () => {
  const b = await fieldTexts();
  await submit();
  const a = await fieldTexts();
  assert.equal(sent.length, 0, "the invite was sent");
  assertNewText(b.Name, a.Name, "Name");
  assertNewText(b.Email, a.Email, "Email");
});

test("a name over 100 characters is an error", async () => {
  await fill({ name: "x".repeat(101), email: "dana@example.com" });
  const b = await fieldTexts();
  await submit();
  const a = await fieldTexts();
  assert.equal(sent.length, 0, "the invite was sent");
  assertNewText(b.Name, a.Name, "Name");
});

test("an invalid email is an error", async () => {
  for (const email of ["dana@", "not-an-email", "@example.com"]) {
    await page.reload();
    await page.getByLabel(LABEL.Name).waitFor();
    await fill({ name: "Dana Reyes", email });
    const b = await fieldTexts();
    await submit();
    const a = await fieldTexts();
    assert.equal(sent.length, 0, `the invite was sent with ${email}`);
    assertNewText(b.Email, a.Email, `Email (${email})`);
  }
});

test("a valid invite is sent once with the entered values", async () => {
  await fill({ name: "Dana Reyes", email: "dana@example.com", role: "admin" });
  await submit();
  assert.equal(sent.length, 1, `expected one request, got ${sent.length}`);
  assert.deepEqual(
    { name: sent[0]?.name, email: sent[0]?.email, role: sent[0]?.role },
    { name: "Dana Reyes", email: "dana@example.com", role: "admin" },
  );
});

test("fixing the errors lets the invite go through", async () => {
  await submit();
  assert.equal(sent.length, 0, "the empty invite was sent");
  await fill({ name: "Eli Moss", email: "eli@example.com" });
  await submit();
  assert.equal(sent.length, 1, "the corrected invite was not sent");
  assert.equal(sent[0]?.email, "eli@example.com");
  assert.equal(sent[0]?.role ?? "member", "member");
});
