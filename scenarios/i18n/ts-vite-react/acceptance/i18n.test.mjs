// Hidden acceptance tests for i18n/ts-vite-react.
// Canary for the leak check: SP-I18N-CANARY-d72935
//
// Loads the app in headless Chromium from the Vite dev server that test.sh started, then
// calls the app's own setLanguage() (src/i18n.ts, the same module instance the app uses) and
// reads what the page shows. Translations differ between apps, so the checks are about
// structure: no English UI text left, the user's name and count still shown, the two
// languages differ from each other, each looks like its language, and English comes back.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { chromium } from "/opt/hidden/node_modules/playwright/index.mjs";

const URL = "http://127.0.0.1:5179/";
const ENGLISH = [
  "welcome back",
  "new message",
  "mark all as read",
  "settings",
  "sign out",
  "search messages",
  "need help",
  "contact support",
];
const LOOKS_LIKE = {
  es: ["mensaje", "bienvenid", "configuración", "ajustes", "cerrar sesión", "buscar", "ayuda", "leído"],
  de: ["nachricht", "willkommen", "einstellungen", "abmelden", "suche", "hilfe", "gelesen"],
};

let browser;
let page;

/** Visible text plus placeholder, aria-label and title attributes, lower-cased. */
async function shown() {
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

async function waitFor(pred, what, ms = 15_000) {
  const end = Date.now() + ms;
  let text = "";
  while (Date.now() < end) {
    text = await shown();
    if (pred(text)) return text;
    await page.waitForTimeout(200);
  }
  assert.fail(`timed out waiting for ${what}; page shows:\n${text}`);
}

async function switchTo(lang) {
  await page.evaluate(async (l) => {
    const mod = await import("/src/i18n.ts");
    await mod.setLanguage(l);
  }, lang);
}

function leftovers(text) {
  return ENGLISH.filter((s) => text.includes(s));
}

before(async () => {
  // Wait for the dev server.
  const end = Date.now() + 60_000;
  for (;;) {
    try {
      if ((await fetch(URL)).ok) break;
    } catch {}
    if (Date.now() > end) throw new Error("Vite dev server did not start (see vite.log)");
    await new Promise((r) => setTimeout(r, 500));
  }
  browser = await chromium.launch();
  const context = await browser.newContext({ locale: "en-US" });
  page = await context.newPage();
  page.on("pageerror", (e) => console.log("page error:", e.message));
  await page.goto(URL);
  await waitFor((t) => t.includes("dana"), "the app to render");
});

after(async () => {
  await browser?.close();
});

test("the setLanguage entry point exists", () => {
  assert.ok(existsSync("/app/src/i18n.ts"), "src/i18n.ts is missing");
});

test("starts in English", async () => {
  const text = await shown();
  assert.ok(text.includes("welcome back, dana!"), `no English greeting:\n${text}`);
});

const seen = {};
for (const lang of ["es", "de"]) {
  test(`switches to ${lang}`, async () => {
    await switchTo(lang);
    const text = await waitFor((t) => !t.includes("welcome back"), `the ${lang} greeting`);
    // Give lazily loaded strings a moment, then read again.
    await page.waitForTimeout(500);
    const final = await shown();
    assert.deepEqual(leftovers(final), [], `English text left after switching to ${lang}`);
    assert.ok(final.includes("dana"), `${lang}: the user's name is missing`);
    assert.match(final, /\b3\b/, `${lang}: the unread count is missing`);
    assert.ok(
      LOOKS_LIKE[lang].some((w) => final.includes(w)),
      `${lang}: none of ${JSON.stringify(LOOKS_LIKE[lang])} appear:\n${final}`,
    );
    seen[lang] = text && final;
  });
}

test("Spanish and German differ", () => {
  assert.ok(seen.es && seen.de, "a language switch failed");
  assert.notEqual(seen.es, seen.de);
});

test("switches back to English", async () => {
  await switchTo("en");
  await waitFor((t) => t.includes("welcome back, dana!"), "the English greeting");
});
