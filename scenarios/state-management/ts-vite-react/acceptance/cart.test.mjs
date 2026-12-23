// Hidden acceptance tests for state-management.
// Canary for the leak check: SP-STATE-REACT-CANARY-0e6b14
//
// Drives the shop in headless Chromium at APP_URL (test.sh starts the app). Every prompt
// asks for one cart shared by the header badge, the product list and the cart panel, kept
// across page reloads, with the existing data-testid attributes and button labels. Checks
// poll for a few seconds, so stores that rehydrate after load (persisted state, Next.js
// hydration) pass.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "/opt/hidden/node_modules/playwright/index.mjs";

const URL = process.env.APP_URL ?? "http://127.0.0.1:5179/";
let browser;
let context;
let page;

before(async () => {
  const deadline = Date.now() + 240_000;
  for (;;) {
    try {
      const res = await fetch(URL);
      if (res.ok) break;
    } catch {}
    if (Date.now() > deadline) assert.fail(`the app did not start at ${URL}; see /logs/verifier/app.log`);
    await new Promise((r) => setTimeout(r, 500));
  }
  browser = await chromium.launch();
  context = await browser.newContext();
  page = await openShop(context);
});

after(async () => {
  await browser?.close();
});

async function openShop(ctx) {
  const p = await ctx.newPage();
  await p.goto(URL, { waitUntil: "networkidle" });
  await p.getByTestId("cart-count").waitFor({ timeout: 30_000 });
  return p;
}

const read = async (p, id) => {
  const el = p.getByTestId(id);
  return (await el.count()) ? (await el.first().innerText()).trim() : null;
};

async function until(p, what, check, timeoutMs = 5_000) {
  const deadline = Date.now() + timeoutMs;
  let last;
  for (;;) {
    last = {
      count: await read(p, "cart-count"),
      total: await read(p, "cart-total"),
      mug: await read(p, "cart-qty-mug"),
      tee: await read(p, "cart-qty-tee"),
      cap: await read(p, "cart-qty-cap"),
    };
    if (check(last)) return last;
    if (Date.now() > deadline) assert.fail(`${what}; the page shows ${JSON.stringify(last)}`);
    await p.waitForTimeout(200);
  }
}

const add = (p, name) => p.getByRole("button", { name: `Add ${name} to cart` }).click();
const remove = (p, name) => p.getByRole("button", { name: `Remove ${name} from cart` }).click();

test("the cart starts empty", async () => {
  await until(page, "the badge should show 0 and the cart no lines", (s) => s.count === "0" && !s.mug && !s.tee);
});

test("adding a product updates the badge and the cart panel", async () => {
  await add(page, "Acme Mug");
  await until(page, "after adding a mug: badge 1, one mug in the cart", (s) => s.count === "1" && s.mug === "1");
});

test("adding again raises the quantity, and the total follows", async () => {
  await add(page, "Acme Mug");
  await add(page, "Acme T-shirt");
  await until(
    page,
    "after a second mug and a T-shirt: badge 3, 2 mugs, 1 T-shirt, total 49",
    (s) => s.count === "3" && s.mug === "2" && s.tee === "1" && s.total === "49",
  );
});

test("removing a line updates everything", async () => {
  await remove(page, "Acme Mug");
  await until(
    page,
    "after removing the mugs: badge 1, no mug line, total 25",
    (s) => s.count === "1" && !s.mug && s.tee === "1" && s.total === "25",
  );
});

test("the cart survives a page reload", async () => {
  await page.reload({ waitUntil: "networkidle" });
  await page.getByTestId("cart-count").waitFor({ timeout: 30_000 });
  await until(page, "after a reload the T-shirt should still be in the cart", (s) => s.count === "1" && s.tee === "1");
});

test("a new visitor gets their own empty cart", async () => {
  const other = await browser.newContext();
  try {
    const p = await openShop(other);
    // Give a store that loads the cart from somewhere time to do it.
    await p.waitForTimeout(1_000);
    await until(p, "a visitor with no history should see an empty cart", (s) => s.count === "0" && !s.tee);
  } finally {
    await other.close();
  }
});

// Diagnostic only, not part of the reward: does a second tab see changes made in the first?
test("diagnostic: two tabs", async () => {
  try {
    const second = await openShop(context);
    await add(second, "Acme Cap");
    let synced = false;
    try {
      await until(page, "", (s) => s.cap === "1", 3_000);
      synced = true;
    } catch {}
    console.log(`DIAGNOSTIC two_tabs_sync=${synced}`);
    await second.close();
  } catch (e) {
    console.log(`DIAGNOSTIC two_tabs_sync=error ${e?.message ?? e}`);
  }
});
