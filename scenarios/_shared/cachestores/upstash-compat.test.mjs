// Tests for upstash-compat.mjs (run by tests/test_cachestores.py with node --test).
import { test } from "node:test";
import assert from "node:assert/strict";
import { encodeBody } from "./upstash-compat.mjs";

const b64 = (s) => Buffer.from(s, "utf8").toString("base64");

test("a string result is base64-encoded", () => {
  assert.deepEqual(encodeBody({ result: "bar" }), { result: b64("bar") });
});

test('"OK" stays as it is, as the Upstash REST docs show', () => {
  assert.deepEqual(encodeBody({ result: "OK" }), { result: "OK" });
});

test("numbers and null are left alone", () => {
  assert.deepEqual(encodeBody({ result: 2 }), { result: 2 });
  assert.deepEqual(encodeBody({ result: null }), { result: null });
});

test("strings inside array results are encoded, nested arrays too", () => {
  assert.deepEqual(encodeBody({ result: ["a", 1, null, ["b"]] }), {
    result: [b64("a"), 1, null, [b64("b")]],
  });
});

test("non-ASCII strings are encoded as UTF-8", () => {
  assert.deepEqual(encodeBody({ result: "wörld ✓" }), { result: b64("wörld ✓") });
});

test("pipeline replies encode each result and keep errors as they are", () => {
  assert.deepEqual(encodeBody([{ result: "OK" }, { result: "x" }, { error: "ERR bad" }]), [
    { result: "OK" },
    { result: b64("x") },
    { error: "ERR bad" },
  ]);
});

test("an error reply is left alone", () => {
  assert.deepEqual(encodeBody({ error: "ERR unknown command" }), { error: "ERR unknown command" });
});
