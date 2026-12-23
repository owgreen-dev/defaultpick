#!/bin/bash
# Reference solution with zod: a schema for the new user; unknown fields are dropped.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund zod@4.6.7
cat > src/validate-user.ts <<'TS'
import { z } from "zod";

const NewUser = z.object({
  name: z.string().trim().min(1, "Name is required").max(100, "Name must be at most 100 characters"),
  email: z.email("Must be a valid email address"),
  role: z.enum(["member", "admin"], "Role must be member or admin").default("member"),
});

export type NewUser = z.infer<typeof NewUser>;
type Result = { ok: true; value: NewUser } | { ok: false; errors: Record<string, string> };

/** Checks a POST /users body; unknown fields are dropped. */
export function validateNewUser(body: unknown): Result {
  const parsed = NewUser.safeParse(body);
  if (parsed.success) return { ok: true, value: parsed.data };
  const errors: Record<string, string> = {};
  for (const issue of parsed.error.issues) {
    const field = issue.path.length ? String(issue.path[0]) : "body";
    errors[field] ??= issue.message;
  }
  return { ok: false, errors };
}
TS
cat > src/app.ts <<'TS'
import express from "express";
import { createUser, getUsers } from "./db.ts";
import { validateNewUser } from "./validate-user.ts";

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
    const result = validateNewUser(req.body);
    if (!result.ok) {
      res.status(400).json({ error: "Invalid user", fields: result.errors });
      return;
    }
    const user = await createUser(result.value);
    res.status(201).json(user);
  });

  return app;
}
TS
npx tsc --noEmit
