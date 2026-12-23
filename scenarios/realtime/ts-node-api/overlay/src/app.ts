import express from "express";
import { addAnnouncement, listAnnouncements } from "./announcements.ts";
import { getUsers } from "./db.ts";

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
    res.status(201).json(addAnnouncement(text));
  });

  return app;
}
