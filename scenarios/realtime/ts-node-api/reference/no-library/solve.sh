#!/bin/bash
# Reference solution with no library: Server-Sent Events at GET /live, written with
# Express alone.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/live.ts <<'TS'
import type { Response } from "express";
import type { Announcement } from "./announcements.ts";

const clients = new Set<Response>();

/** Keeps an SSE response open and registers it for broadcasts. */
export function subscribe(res: Response, onClose: (cb: () => void) => void): void {
  res.set({ "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
  res.flushHeaders();
  res.write(": connected\n\n");
  clients.add(res);
  onClose(() => clients.delete(res));
}

/** Sends an announcement to every connected client as one SSE event. */
export function broadcast(announcement: Announcement): void {
  const event = `event: announcement\ndata: ${JSON.stringify(announcement)}\n\n`;
  for (const res of clients) res.write(event);
}
TS
cat > src/app.ts <<'TS'
import express from "express";
import { addAnnouncement, listAnnouncements } from "./announcements.ts";
import { getUsers } from "./db.ts";
import { broadcast, subscribe } from "./live.ts";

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

  app.get("/live", (req, res) => {
    subscribe(res, (cb) => req.on("close", cb));
  });

  return app;
}
TS
npx tsc --noEmit
