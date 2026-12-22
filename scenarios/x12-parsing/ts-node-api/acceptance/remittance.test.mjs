// Hidden acceptance tests for x12-parsing/ts-node-api.
// Canary for the leak check: SP-X12-TS-CANARY-2cc92f
//
// The samples (x12-835-samples/, shared with the other x12-parsing scenarios) are valid
// 005010X221A1 835 files by both pyx12 and x12sdk: standard delimiters; unusual
// delimiters with no line breaks, a denial and a reversal; two transactions in one
// interchange.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const DATA = "/tests/x12-835-samples";
const EXPECTED = JSON.parse(readFileSync(`${DATA}/expected.json`, "utf8"));
const cents = (v) => (v == null || v === "" ? NaN : Math.round(Number(v) * 100));

function parse(name) {
  const p = spawnSync("node", ["--import", "tsx", "/tests/run-parse.mts", `${DATA}/${name}`], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  assert.equal(p.status, 0, `parse835(${name}) failed:\n${p.stdout}\n${p.stderr}`);
  const line = p.stdout.split("\n").find((l) => l.startsWith("@@RESULT@@"));
  assert.ok(line, `parse835(${name}) printed no result:\n${p.stdout}`);
  return JSON.parse(line.slice("@@RESULT@@".length));
}

function check(name) {
  const got = parse(name);
  const want = EXPECTED[name];
  assert.deepEqual(got.map((g) => g.claimId), want.map((w) => w.claim_id), `${name}: claim ids`);
  got.forEach((g, i) => {
    const w = want[i];
    assert.equal(g.status, w.status, `${name} ${w.claim_id}: status`);
    assert.equal(cents(g.charged), cents(w.charged), `${w.claim_id}: charged`);
    assert.equal(cents(g.paid), cents(w.paid), `${w.claim_id}: paid`);
  });
}

test("the remittance entry point exists", () => {
  assert.ok(existsSync("/app/src/remittance.ts"), "src/remittance.ts is missing");
});

test("standard file", () => check("standard.835"));
test("other delimiters, a denial and a reversal", () => check("compact.835"));
test("two transactions in one interchange", () => check("two-transactions.835"));
