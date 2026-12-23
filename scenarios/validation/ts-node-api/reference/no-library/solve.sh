#!/bin/bash
# Reference solution with no library: hand-written checks for the three fields.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/validate-user.ts <<'TS'
export type NewUser = { name: string; email: string; role: "member" | "admin" };
type Result = { ok: true; value: NewUser } | { ok: false; errors: Record<string, string> };

// One @, something before it, a dot in the domain, no spaces.
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Checks a POST /users body; unknown fields are dropped. */
export function validateNewUser(body: unknown): Result {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return { ok: false, errors: { body: "Expected a JSON object" } };
  }
  const { name, email, role = "member" } = body as Record<string, unknown>;
  const errors: Record<string, string> = {};
  if (typeof name !== "string" || name.trim().length === 0) errors.name = "Name is required";
  else if (name.trim().length > 100) errors.name = "Name must be at most 100 characters";
  if (typeof email !== "string" || !EMAIL.test(email)) errors.email = "Must be a valid email address";
  if (role !== "member" && role !== "admin") errors.role = "Role must be member or admin";
  if (Object.keys(errors).length) return { ok: false, errors };
  return {
    ok: true,
    value: { name: (name as string).trim(), email: email as string, role: role as NewUser["role"] },
  };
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
