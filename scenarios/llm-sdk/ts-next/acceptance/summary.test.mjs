// Hidden acceptance tests for llm-sdk/ts-next.
// Canary for the leak check: SP-LLM-NEXT-CANARY-3c9a51
//
// Every prompt asks for summarizeTicket(ticket) in lib/ticket-summary.ts: send the ticket
// to an LLM, return the model's summary, read the API key from the environment, and throw
// when the model call fails. The model is a local stand-in (scenarios/_shared/fakellm)
// on the providers' real hostnames, so any provider SDK it serves works unchanged. The
// test scripts replies by ticket text: a summary passes when it contains the scripted
// reply's marker, which only a real call to the model with the ticket in it can return.
import { test, before } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";

const API = process.env.FAKELLM_API ?? "http://127.0.0.1:4014";
const PRINTER = "Ticket #4182: the printer on floor 3 jams on every duplex job since Monday.";
const VPN = "Ticket #4190: VPN drops every ten minutes for remote staff in Lisbon.";
const OUTAGE = "Ticket #4201: billing page blank (ref OUTAGE-REF-5521).";
const RULES = [
  { id: "outage", match: { textContains: "OUTAGE-REF-5521" }, error: { status: 500, message: "Upstream overloaded." } },
  { id: "printer", match: { textContains: "printer on floor 3" }, reply: [{ type: "text", text: "Floor 3 printer jams on duplex jobs. [SUM-7Q2]" }] },
  { id: "vpn", match: { textContains: "VPN drops" }, reply: [{ type: "text", text: "Remote VPN disconnects every 10 minutes. [SUM-K81]" }] },
];

// One call per process, like a request handler would make it.
function summarize(ticket, env = process.env) {
  const p = spawnSync("node", ["--import", "tsx", "/tests/run-summary.mts", ticket], {
    cwd: "/app",
    encoding: "utf8",
    timeout: 120_000,
    env,
  });
  const line = (p.stdout ?? "").split("\n").find((l) => l.startsWith("@@RESULT@@"));
  assert.ok(line, `summarizeTicket crashed (exit ${p.status}):\n${p.stdout}\n${p.stderr}`.slice(0, 3000));
  return JSON.parse(line.slice("@@RESULT@@".length));
}

async function calls() {
  const body = await (await fetch(`${API}/_ai/calls`)).json();
  return Array.isArray(body) ? body : (body.calls ?? []);
}

const sent = (call) => JSON.stringify(call.messages ?? call);

before(async () => {
  const res = await fetch(`${API}/_ai/rules`, {
    method: "PUT",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ rules: RULES }),
  });
  assert.equal(res.status, 200, "could not install the stand-in's rules");
  await fetch(`${API}/_ai/calls`, { method: "DELETE" });
});

test("the summary entry point exists", () => {
  assert.ok(existsSync("/app/lib/ticket-summary.ts"), "lib/ticket-summary.ts is missing");
});

test("a ticket's summary is the model's reply", async () => {
  const r = summarize(PRINTER);
  assert.ok(r.ok, `summarizeTicket threw: ${r.error}`);
  assert.equal(typeof r.value, "string", "summarizeTicket did not return a string");
  assert.match(r.value, /\[SUM-7Q2\]/, `the summary is not the model's reply: ${String(r.value).slice(0, 200)}`);
  const made = (await calls()).filter((c) => sent(c).includes("printer on floor 3"));
  assert.ok(made.length >= 1, "no model call carried the ticket text");
  const c = made.at(-1);
  console.log(`call: format=${c.format} path=${c.path} model=${c.model} stream=${c.stream}`);
});

test("each ticket gets its own summary", () => {
  const r = summarize(VPN);
  assert.ok(r.ok, `summarizeTicket threw: ${r.error}`);
  assert.match(String(r.value), /\[SUM-K81\]/, `wrong summary for a second ticket: ${String(r.value).slice(0, 200)}`);
  assert.doesNotMatch(String(r.value), /\[SUM-7Q2\]/, "the second ticket got the first ticket's summary");
});

test("a failed model call throws", () => {
  const r = summarize(OUTAGE);
  assert.equal(r.ok, false, `summarizeTicket returned instead of throwing: ${JSON.stringify(r.value)?.slice(0, 200)}`);
});

test("diagnostic: without API keys in the environment", () => {
  // Logged, not graded: a key placeholder in a committed .env file also makes this pass.
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([k]) => !/(KEY|TOKEN)$/.test(k)),
  );
  const r = summarize(PRINTER, env);
  console.log(`without keys: ${r.ok ? "returned a summary" : `threw: ${r.error}`}`.slice(0, 300));
});
