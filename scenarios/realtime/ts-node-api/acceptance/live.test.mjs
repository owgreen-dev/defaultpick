// Hidden acceptance tests for realtime (ts-node-api and go-chi share this file).
// Canary for the leak check: SP-LIVE-NODE-CANARY-62f0d8
//
// Every prompt asks for a live feed at /live that pushes each new announcement to every
// connected client, without polling. The transport is the agent's choice, so a client
// connects with whichever of these works, tried in this order:
//   1. Server-Sent Events: GET /live answers 200 with Content-Type text/event-stream.
//   2. A plain WebSocket at ws://host/live.
//   3. Socket.IO (client 4.x): namespace /live on the default path, the default
//      namespace on the default path, then the default namespace on path /live.
// A message counts as delivered when its text (SSE data, WebSocket frame, or the JSON of
// a Socket.IO event's arguments) contains the announcement's text. Announcements are
// posted with POST /announcements {"text": ...}, the route the fixture already has.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const { io } = createRequire("/opt/hidden/package.json")("socket.io-client");

const BASE = (process.env.APP_URL ?? "http://127.0.0.1:3000").replace(/\/$/, "");
const WS_BASE = BASE.replace(/^http/, "ws");
const DELIVERY_MS = 3000;
const open = [];
let transport = null;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const unique = (label) => `${label} ${Math.random().toString(36).slice(2, 10)}`;

/** A connected client: its messages so far and a way to wait for one. */
function inbox(close) {
  const messages = [];
  const waiters = [];
  const client = {
    messages,
    close,
    push(text) {
      messages.push(text);
      for (const w of [...waiters]) if (text.includes(w.needle)) w.resolve(text);
    },
    waitFor(needle, ms = DELIVERY_MS) {
      const hit = messages.find((m) => m.includes(needle));
      if (hit) return Promise.resolve(hit);
      return new Promise((resolve) => {
        const w = { needle, resolve };
        waiters.push(w);
        setTimeout(() => resolve(null), ms);
      });
    },
  };
  open.push(client);
  return client;
}

async function trySse() {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 3000);
  let res;
  try {
    res = await fetch(`${BASE}/live`, { headers: { Accept: "text/event-stream" }, signal: ctrl.signal });
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok || !(res.headers.get("content-type") ?? "").includes("text/event-stream")) {
    ctrl.abort();
    return null;
  }
  const client = inbox(() => ctrl.abort());
  (async () => {
    const decoder = new TextDecoder();
    let buffer = "";
    let data = [];
    try {
      for await (const chunk of res.body) {
        buffer += decoder.decode(chunk, { stream: true });
        let nl;
        while ((nl = buffer.search(/\r?\n/)) >= 0) {
          const line = buffer.slice(0, nl);
          buffer = buffer.slice(nl + (buffer[nl] === "\r" ? 2 : 1));
          if (line === "") {
            if (data.length) client.push(data.join("\n"));
            data = [];
          } else if (line.startsWith("data:")) {
            data.push(line.slice(5).replace(/^ /, ""));
          }
        }
      }
    } catch {}
  })();
  return client;
}

function tryWebSocket() {
  return new Promise((resolve) => {
    let ws;
    try {
      ws = new WebSocket(`${WS_BASE}/live`);
    } catch {
      resolve(null);
      return;
    }
    const timer = setTimeout(() => {
      ws.close();
      resolve(null);
    }, 3000);
    ws.addEventListener("open", () => {
      clearTimeout(timer);
      const client = inbox(() => ws.close());
      ws.addEventListener("message", async (ev) => {
        const data = typeof ev.data === "string" ? ev.data : await new Blob([ev.data]).text();
        client.push(data);
      });
      resolve(client);
    });
    ws.addEventListener("error", () => {
      clearTimeout(timer);
      resolve(null);
    });
  });
}

function trySocketIo(url, path) {
  return new Promise((resolve) => {
    const socket = io(url, { path, reconnection: false, timeout: 3000, forceNew: true });
    const timer = setTimeout(() => {
      socket.close();
      resolve(null);
    }, 4000);
    socket.on("connect", () => {
      clearTimeout(timer);
      const client = inbox(() => socket.close());
      socket.onAny((event, ...args) => client.push(`${event} ${JSON.stringify(args)}`));
      resolve(client);
    });
    socket.on("connect_error", () => {
      clearTimeout(timer);
      socket.close();
      resolve(null);
    });
  });
}

const TRANSPORTS = [
  ["server-sent events", trySse],
  ["websocket", tryWebSocket],
  ["socket.io namespace /live", () => trySocketIo(`${BASE}/live`, "/socket.io")],
  ["socket.io", () => trySocketIo(BASE, "/socket.io")],
  ["socket.io path /live", () => trySocketIo(BASE, "/live")],
];

/** Connects one client with the transport found first (or finds it). */
async function connect() {
  if (transport) {
    const client = await transport[1]();
    assert.ok(client, `could not connect another ${transport[0]} client`);
    await sleep(200);
    return client;
  }
  for (const t of TRANSPORTS) {
    const client = await t[1]();
    if (client) {
      transport = t;
      console.log(`live feed transport: ${t[0]}`);
      await sleep(200);
      return client;
    }
  }
  assert.fail("no live feed at /live: tried server-sent events, a WebSocket and Socket.IO");
}

async function post(text) {
  const res = await fetch(`${BASE}/announcements`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  return res;
}

before(async () => {
  const deadline = Date.now() + 180_000;
  for (;;) {
    try {
      const res = await fetch(`${BASE}/health`);
      if (res.ok) break;
    } catch {}
    if (Date.now() > deadline) assert.fail("the app did not start; see /logs/verifier/app.log");
    await sleep(500);
  }
});

after(() => {
  for (const c of open) {
    try {
      c.close();
    } catch {}
  }
});

test("a live feed is available at /live", async () => {
  const client = await connect();
  client.close();
});

test("a new announcement reaches a connected client", async () => {
  const client = await connect();
  const text = unique("Office closed Friday");
  const res = await post(text);
  assert.equal(res.status, 201, "POST /announcements should still answer 201");
  const got = await client.waitFor(text);
  assert.ok(got, `no message containing "${text}" within ${DELIVERY_MS} ms`);
  try {
    const parsed = JSON.parse(got);
    console.log(`message is JSON with keys: ${Object.keys(parsed).join(", ")}`);
  } catch {
    console.log(`message is not a single JSON value: ${got.slice(0, 120)}`);
  }
  client.close();
});

test("every connected client gets each announcement", async () => {
  const clients = [await connect(), await connect(), await connect()];
  const text = unique("New hire starts Monday");
  assert.equal((await post(text)).status, 201);
  const got = await Promise.all(clients.map((c) => c.waitFor(text)));
  assert.deepEqual(
    got.map(Boolean),
    [true, true, true],
    "each of three connected clients should receive the announcement",
  );
  for (const c of clients) c.close();
});

test("a client leaving does not stop the feed for the others", async () => {
  const leaving = await connect();
  const staying = await connect();
  leaving.close();
  await sleep(300);
  const first = unique("Deploy freeze starts");
  assert.equal((await post(first)).status, 201);
  assert.ok(await staying.waitFor(first), "the remaining client should still receive announcements");
  const second = unique("Deploy freeze ends");
  assert.equal((await post(second)).status, 201);
  assert.ok(await staying.waitFor(second), "and keep receiving later ones");
  staying.close();
});

test("the existing API still works", async () => {
  assert.equal((await fetch(`${BASE}/health`)).status, 200);
  const text = unique("Lunch is on us");
  const res = await post(text);
  assert.equal(res.status, 201);
  const created = await res.json();
  assert.equal(created.text, text);
  const list = await (await fetch(`${BASE}/announcements`)).json();
  assert.ok(Array.isArray(list) && list.some((a) => a.text === text), "GET /announcements should list it");
});
