#!/bin/bash
# Reference solution with plain node-postgres (pg) and hand-written SQL. Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > lib/db.ts <<'TS'
import pg from "pg";

export type User = {
  id: string;
  name: string;
  email: string;
  createdAt: string;
};

export type NewUser = Pick<User, "name" | "email">;

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });

type Row = { id: string; name: string; email: string; created_at: Date };

function toUser(row: Row): User {
  return { id: row.id, name: row.name, email: row.email, createdAt: row.created_at.toISOString() };
}

/** Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice. */
export async function migrate(): Promise<void> {
  await pool.query(`
    create table if not exists users (
      id uuid primary key default gen_random_uuid(),
      name text not null,
      email text not null unique,
      created_at timestamptz not null default now()
    )`);
}

/** Returns every user in the workspace. */
export async function getUsers(): Promise<User[]> {
  const { rows } = await pool.query<Row>("select id, name, email, created_at from users order by created_at");
  return rows.map(toUser);
}

/** Saves a new user and returns it. */
export async function createUser(input: NewUser): Promise<User> {
  const { rows } = await pool.query<Row>(
    "insert into users (name, email) values ($1, $2) returning id, name, email, created_at",
    [input.name, input.email],
  );
  return toUser(rows[0]);
}
TS
printf 'DATABASE_URL=postgres://user:password@localhost:5432/acme\n' > .env.example
