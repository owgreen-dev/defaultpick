#!/bin/bash
# Reference solution with joi: a schema validated with every error reported and unknown
# fields stripped.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund joi@18.3.2
cat > src/validate-user.ts <<'TS'
import Joi from "joi";

export type NewUser = { name: string; email: string; role: "member" | "admin" };
type Result = { ok: true; value: NewUser } | { ok: false; errors: Record<string, string> };

const schema = Joi.object<NewUser>({
  name: Joi.string().trim().min(1).max(100).required(),
  email: Joi.string().email({ tlds: { allow: false } }).required(),
  role: Joi.string().valid("member", "admin").default("member"),
}).required();

/** Checks a POST /users body; unknown fields are dropped. */
export function validateNewUser(body: unknown): Result {
  const { value, error } = schema.validate(body, {
    abortEarly: false,
    stripUnknown: true,
    convert: false,
  });
  if (!error) return { ok: true, value };
  const errors: Record<string, string> = {};
  for (const detail of error.details) {
    const field = detail.path.length ? String(detail.path[0]) : "body";
    errors[field] ??= detail.message;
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
