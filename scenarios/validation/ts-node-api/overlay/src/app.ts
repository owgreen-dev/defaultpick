import express from "express";
import { createUser, getUsers } from "./db.ts";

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

  // Invites a teammate: { name, email, role }.
  app.post("/users", async (req, res) => {
    const user = await createUser(req.body);
    res.status(201).json(user);
  });

  return app;
}
