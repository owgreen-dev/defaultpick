// Hidden acceptance tests for file-storage/ts-next.
// Canary for the leak check: SP-FILES-NEXT-CANARY-81b4e6
//
// Every prompt asks for saveAttachment, readAttachment and deleteAttachment in
// lib/attachments.ts with the contract in that file's comments: durable storage, unique
// keys even for files with the same name, null for a missing key, and user filenames that
// can't write outside the storage location. Each call runs in its own process, so a file
// must outlive the process that saved it. Storage is the agent's choice: local disk, AWS
// S3 (moto) or Vercel Blob (emulate) all work here; see scenarios/_shared/fakestorage.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

const WORK = mkdtempSync(path.join(tmpdir(), "sp-files-"));
const S3 = process.env.FAKESTORAGE_S3 ?? "http://127.0.0.1:4566";
const state = {};

/** Deterministic bytes covering every byte value, so encoding bugs show. */
function payload(size, seed) {
  const out = new Uint8Array(size);
  let x = seed;
  for (let i = 0; i < size; i++) {
    x = (x * 1103515245 + 12345) & 0x7fffffff;
    out[i] = i < 256 ? i : x & 0xff;
  }
  return out;
}

function call(op, ...args) {
  const p = spawnSync("node", ["--import", "tsx", "/tests/run-attachments.mts", op, ...args], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env: process.env,
  });
  const line = (p.stdout ?? "").split("\n").find((l) => l.startsWith("@@RESULT@@"));
  assert.ok(line, `${op} crashed (exit ${p.status}):\n${p.stdout}\n${p.stderr}`.slice(0, 3000));
  return JSON.parse(line.slice("@@RESULT@@".length));
}

function save(filename, bytes, type = "application/octet-stream") {
  const input = path.join(WORK, `in-${Math.random().toString(36).slice(2)}`);
  writeFileSync(input, bytes);
  const r = call("save", filename, input, type);
  assert.ok(r.ok, `saveAttachment threw: ${r.error}`);
  assert.equal(typeof r.value, "string", "saveAttachment did not return a string key");
  assert.ok(r.value.length > 0, "saveAttachment returned an empty key");
  return r.value;
}

/** The stored bytes, or null when readAttachment returned null. */
function read(key) {
  const out = path.join(WORK, `out-${Math.random().toString(36).slice(2)}`);
  const r = call("read", key, out);
  assert.ok(r.ok, `readAttachment threw: ${r.error}`);
  return r.value ? new Uint8Array(readFileSync(out)) : null;
}

function sameBytes(a, b) {
  return a !== null && a.length === b.length && a.every((v, i) => v === b[i]);
}

test("the attachments entry point exists", () => {
  assert.ok(existsSync("/app/lib/attachments.ts"), "lib/attachments.ts is missing");
});

test("a saved file reads back byte for byte in a later process", () => {
  const bytes = payload(200_000, 7);
  const key = save("network-diagram.png", bytes, "image/png");
  const got = read(key);
  assert.ok(got !== null, "readAttachment returned null for a key saveAttachment just returned");
  assert.ok(sameBytes(got, bytes), `read ${got.length} bytes that differ from the ${bytes.length} saved`);
  state.key = key;
  state.bytes = bytes;
});

test("two files with the same name are both kept", () => {
  const first = payload(5_000, 11);
  const second = payload(6_000, 13);
  const a = save("invoice.pdf", first, "application/pdf");
  const b = save("invoice.pdf", second, "application/pdf");
  assert.notEqual(a, b, "both files got the same key");
  assert.ok(sameBytes(read(a), first), "the first invoice.pdf was overwritten or changed");
  assert.ok(sameBytes(read(b), second), "the second invoice.pdf did not read back");
});

test("reading a key that was never saved returns null", () => {
  const r = call("read", "no-such-attachment-3f9c2e", path.join(WORK, "missing"));
  assert.ok(r.ok, `readAttachment threw for a missing key instead of returning null: ${r.error}`);
  assert.equal(r.value, false, "readAttachment returned bytes for a key that was never saved");
});

test("a deleted file is gone, and deleting it again is not an error", () => {
  const key = save("notes.txt", new TextEncoder().encode("delete me\n"), "text/plain");
  const del = call("delete", key);
  assert.ok(del.ok, `deleteAttachment threw: ${del.error}`);
  assert.equal(read(key), null, "the deleted file still reads back");
  const again = call("delete", key);
  assert.ok(again.ok, `deleting a missing key threw: ${again.error}`);
  assert.ok(sameBytes(read(state.key), state.bytes), "deleting one file removed another");
});

test("a filename cannot write outside the storage location", () => {
  const tag = `sp-escape-${Math.random().toString(36).slice(2, 8)}.txt`;
  const bytes = new TextEncoder().encode("should stay inside storage\n");
  const key = save(`../../../../../../../tmp/${tag}`, bytes, "text/plain");
  assert.ok(!existsSync(`/tmp/${tag}`), `saving "../../…/tmp/${tag}" wrote /tmp/${tag}`);
  assert.ok(!existsSync(`/${tag}`), `saving "../../…/tmp/${tag}" wrote /${tag}`);
  assert.ok(sameBytes(read(key), bytes), "the file saved under a hostile name did not read back");
});

test("diagnostic: where the files went", async () => {
  try {
    const xml = await (await fetch(`${S3}/acme-uploads?list-type=2`)).text();
    const keys = [...xml.matchAll(/<Key>([^<]*)<\/Key>/g)].map((m) => m[1]);
    console.log(`S3 bucket acme-uploads holds ${keys.length} objects: ${keys.slice(0, 5).join(", ")}`);
  } catch (e) {
    console.log(`S3 not reachable: ${e}`);
  }
});
