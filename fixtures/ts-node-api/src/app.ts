import express from "express";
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

  return app;
}
