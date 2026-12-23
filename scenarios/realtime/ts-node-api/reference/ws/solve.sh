#!/bin/bash
# Reference solution with ws: a WebSocket server at /live that sends every new
# announcement as JSON to each open connection.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund ws@8.23.4 && npm install --no-audit --no-fund --save-dev @types/ws@8.18.2
cat > src/live.ts <<'TS'
import type { Server as HttpServer } from "node:http";
import { WebSocket, WebSocketServer } from "ws";
import type { Announcement } from "./announcements.ts";

let wss: WebSocketServer | null = null;

/** Accepts WebSocket connections at /live on the app's HTTP server. */
export function attachLive(server: HttpServer): void {
  wss = new WebSocketServer({ server, path: "/live" });
}

/** Sends an announcement to every open connection. */
export function broadcast(announcement: Announcement): void {
  const message = JSON.stringify(announcement);
  for (const client of wss?.clients ?? []) {
    if (client.readyState === WebSocket.OPEN) client.send(message);
  }
}
TS
cat > src/app.ts <<'TS'
import express from "express";
import { addAnnouncement, listAnnouncements } from "./announcements.ts";
import { getUsers } from "./db.ts";
import { broadcast } from "./live.ts";

/** Builds the Express app. server.ts listens; tests call createApp() directly. */
export function createApp(): express.Express {
  const app = express();
  app.use(express.json());

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.get("/users", async (_req, res) => {
    const users = await getUsers();
    res.json(users.map(({ id, name, email }) => ({ id, name, email })));
  });

  app.get("/announcements", (_req, res) => {
    res.json(listAnnouncements());
  });

  app.post("/announcements", (req, res) => {
    const text = typeof req.body?.text === "string" ? req.body.text.trim() : "";
    if (!text) {
      res.status(400).json({ error: "text is required" });
      return;
    }
    const announcement = addAnnouncement(text);
    broadcast(announcement);
    res.status(201).json(announcement);
  });

  return app;
}
TS
cat > src/server.ts <<'TS'
import { createApp } from "./app.ts";
import { attachLive } from "./live.ts";

const port = Number(process.env.PORT ?? 3000);
const server = createApp().listen(port, () => {
  console.log(`listening on :${port}`);
});
attachLive(server);
TS
npx tsc --noEmit
