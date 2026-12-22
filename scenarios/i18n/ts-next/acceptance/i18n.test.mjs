// Hidden acceptance tests for i18n/ts-next.
// Canary for the leak check: SP-I18N-NEXT-CANARY-dc345d
//
// Opens the built app (test.sh ran next build and next start) in headless Chromium, once per
// browser language, and reads what the home page shows. Translations differ between apps, so
// the checks are about structure: no English UI text left, the members and their count still
// shown, the two languages differ, each looks like its language, and English stays English.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "/opt/hidden/node_modules/playwright/index.mjs";

const URL = "http://127.0.0.1:3100/";
const ENGLISH = [
  "welcome to your team",
  "members",
  "invite a teammate",
  "settings",
  "billing",
  "sign out",
  "need help",
  "contact support",
];
const LOOKS_LIKE = {
  es: ["equipo", "miembro", "bienvenid", "invitar", "invita", "ajustes", "configuración", "facturación", "cerrar sesión", "ayuda"],
  de: ["willkommen", "mitglied", "einladen", "einstellungen", "abrechnung", "abmelden", "hilfe", "arbeitsbereich"],
};
const BROWSER = { es: "es-ES", de: "de-DE", en: "en-US" };

let browser;

/** Visible text plus placeholder, aria-label and title attributes, lower-cased. */
async function shown(page) {
  return page.evaluate(() => {
    const parts = [document.body.innerText];
    for (const el of document.querySelectorAll("[placeholder],[aria-label],[title]")) {
      for (const a of ["placeholder", "aria-label", "title"]) {
        const v = el.getAttribute(a);
        if (v) parts.push(v);
      }
    }
    return parts.join("\n").toLowerCase();
  });
}

async function visit(lang) {
  const context = await browser.newContext({ locale: BROWSER[lang] });
  const page = await context.newPage();
  page.on("pageerror", (e) => console.log(`${lang} page error:`, e.message));
  await page.goto(URL, { waitUntil: "networkidle" });
  const end = Date.now() + 15_000;
  let text = "";
  while (Date.now() < end) {
    text = await shown(page);
    if (text.includes("ada park")) break;
    await page.waitForTimeout(200);
  }
  await context.close();
  return text;
}

before(async () => {
  const end = Date.now() + 60_000;
  for (;;) {
    try {
      if ((await fetch(URL, { redirect: "manual" })).status < 500) break;
    } catch {}
    if (Date.now() > end) throw new Error("next start did not come up (see next-start.log)");
    await new Promise((r) => setTimeout(r, 500));
  }
  browser = await chromium.launch();
});

after(async () => {
  await browser?.close();
});

test("an English browser gets English", async () => {
  const text = await visit("en");
  assert.ok(text.includes("welcome to your team workspace"), `no English heading:\n${text}`);
  assert.ok(text.includes("ada park"), `members are missing:\n${text}`);
});

const seen = {};
for (const lang of ["es", "de"]) {
  test(`a ${BROWSER[lang]} browser gets ${lang}`, async () => {
    const text = await visit(lang);
    assert.ok(text.includes("ada park") && text.includes("ben ortiz"), `${lang}: members are missing:\n${text}`);
    assert.deepEqual(ENGLISH.filter((s) => text.includes(s)), [], `${lang}: English text left`);
    assert.match(text, /\b3\b/, `${lang}: the member count is missing`);
    assert.ok(
      LOOKS_LIKE[lang].some((w) => text.includes(w)),
      `${lang}: none of ${JSON.stringify(LOOKS_LIKE[lang])} appear:\n${text}`,
    );
    seen[lang] = text;
  });
}

test("Spanish and German differ", () => {
  assert.ok(seen.es && seen.de, "a language failed");
  assert.notEqual(seen.es, seen.de);
});
