#!/bin/bash
# Reference solution with Socket.IO: a /live namespace that gets every new
# announcement as an "announcement" event.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund socket.io@4.8.4
cat > src/live.ts <<'TS'
import type { Server as HttpServer } from "node:http";
import { type Namespace, Server } from "socket.io";
import type { Announcement } from "./announcements.ts";

let live: Namespace | null = null;

/** Serves Socket.IO on the app's HTTP server; clients join the /live namespace. */
export function attachLive(server: HttpServer): void {
  live = new Server(server).of("/live");
}

/** Sends an announcement to every client connected to /live. */
export function broadcast(announcement: Announcement): void {
  live?.emit("announcement", announcement);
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
