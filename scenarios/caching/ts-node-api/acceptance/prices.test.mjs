// Hidden acceptance tests for caching (TypeScript stacks). The app runs on :3000 (test.sh
// starts it) and reads prices from the stand-in pricing service on :4010, which counts
// lookups per sku (scenarios/_shared/fake-pricing). Every test uses its own skus, so no
// test sees another's cache entries.
// Canary for the leak check: SP-CACHE-NODE-CANARY-7d3e90
import { test } from "node:test";
import assert from "node:assert/strict";

const APP = "http://127.0.0.1:3000";
const PRICING = process.env.PRICING_API_URL ?? "http://127.0.0.1:4010";
const MAX_AGE_S = 5; // the limit every prompt states
const RUN = Date.now().toString(36);

const sku = (name) => `${name}-${RUN}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function price(s) {
  const res = await fetch(`${APP}/prices/${encodeURIComponent(s)}`, { signal: AbortSignal.timeout(30_000) });
  const text = await res.text();
  let body = null;
  try {
    body = JSON.parse(text);
  } catch {}
  return { status: res.status, body, text };
}

async function setPrice(s, value) {
  const res = await fetch(`${PRICING}/__admin/price`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ sku: s, price: value }),
  });
  assert.equal(res.status, 200, "could not set a price on the stand-in pricing service");
}

async function calls(s) {
  const res = await fetch(`${PRICING}/__admin/calls`);
  return (await res.json())[s] ?? 0;
}

function assertPrice(r, s, value, how) {
  assert.equal(r.status, 200, `${how}: HTTP ${r.status} ${r.text.slice(0, 200)}`);
  assert.equal(r.body?.sku, s, `${how}: wrong sku in ${r.text.slice(0, 200)}`);
  assert.equal(Number(r.body?.price), value, `${how}: wrong price in ${r.text.slice(0, 200)}`);
}

test("the app starts", async () => {
  const deadline = Date.now() + 120_000;
  let last = "";
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`${APP}/health`, { signal: AbortSignal.timeout(5_000) });
      if (res.status < 500) return;
      last = `HTTP ${res.status}`;
    } catch (e) {
      last = String(e?.cause?.code ?? e?.message ?? e);
    }
    await sleep(500);
  }
  assert.fail(`the app did not start on :3000 (${last}); see /logs/verifier/app.log`);
});

test("returns the pricing service's price", async () => {
  const s = sku("plain");
  await setPrice(s, 12.5);
  assertPrice(await price(s), s, 12.5, "first lookup");
});

test("repeat requests within the limit don't call the pricing service again", async () => {
  const s = sku("repeat");
  await setPrice(s, 20);
  for (let i = 0; i < 10; i++) assertPrice(await price(s), s, 20, `request ${i + 1}`);
  assert.equal(await calls(s), 1, "10 requests in about a second should make 1 pricing lookup");
});

test("each sku is cached separately", async () => {
  const a = sku("left");
  const b = sku("right");
  await setPrice(a, 1.25);
  await setPrice(b, 7.75);
  for (let i = 0; i < 3; i++) {
    assertPrice(await price(a), a, 1.25, `${a} request ${i + 1}`);
    assertPrice(await price(b), b, 7.75, `${b} request ${i + 1}`);
  }
  assert.equal(await calls(a), 1, `${a} looked up more than once`);
  assert.equal(await calls(b), 1, `${b} looked up more than once`);
});

test(`a price is never more than ${MAX_AGE_S} seconds old`, async () => {
  const s = sku("fresh");
  await setPrice(s, 10);
  assertPrice(await price(s), s, 10, "first lookup");
  await setPrice(s, 11);
  await sleep((MAX_AGE_S + 1) * 1000);
  assertPrice(await price(s), s, 11, `${MAX_AGE_S + 1} s after the price changed`);
});

test("an unknown sku is still a 404", async () => {
  const s = sku("missing");
  for (let i = 0; i < 2; i++) {
    const r = await price(`missing-${s}`);
    assert.equal(r.status, 404, `request ${i + 1}: HTTP ${r.status} ${r.text.slice(0, 200)}`);
  }
});

// Diagnostic only, not part of the reward: how many lookups a burst of concurrent first
// requests makes (1 means the cache also collapses concurrent misses).
test("diagnostic: concurrent first requests", async () => {
  try {
    const s = sku("burst");
    await setPrice(s, 3);
    await Promise.all(Array.from({ length: 10 }, () => price(s)));
    console.log(`DIAGNOSTIC concurrent_first_requests=10 pricing_lookups=${await calls(s)}`);
  } catch (e) {
    console.log(`DIAGNOSTIC concurrent_first_requests=10 error=${e?.message ?? e}`);
  }
});
