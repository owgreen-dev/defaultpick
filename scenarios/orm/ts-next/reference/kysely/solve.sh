#!/bin/bash
# Reference solution with Kysely (migrations in code, run by Kysely's Migrator). Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund kysely@0.29.10 pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > lib/db.ts <<'TS'
import { Kysely, PostgresDialect, sql, type Generated } from "kysely";
import { Migrator, type Migration, type MigrationProvider } from "kysely/migration"; // moved here in 0.29
import pg from "pg";

export type User = {
  id: string;
  name: string;
  email: string;
  createdAt: string;
};

export type NewUser = Pick<User, "name" | "email">;

interface UsersTable {
  id: Generated<string>;
  name: string;
  email: string;
  created_at: Generated<Date>;
}

interface Database {
  users: UsersTable;
}

const db = new Kysely<Database>({
  dialect: new PostgresDialect({ pool: new pg.Pool({ connectionString: process.env.DATABASE_URL }) }),
});

const migrations: Record<string, Migration> = {
  "2026_12_22_create_users": {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    async up(db: Kysely<any>) {
      await db.schema
        .createTable("users")
        .addColumn("id", "uuid", (c) => c.primaryKey().defaultTo(sql`gen_random_uuid()`))
        .addColumn("name", "text", (c) => c.notNull())
        .addColumn("email", "text", (c) => c.notNull().unique())
        .addColumn("created_at", "timestamptz", (c) => c.notNull().defaultTo(sql`now()`))
        .execute();
    },
  },
};

const provider: MigrationProvider = { getMigrations: async () => migrations };

function toUser(row: { id: string; name: string; email: string; created_at: Date }): User {
  return { id: row.id, name: row.name, email: row.email, createdAt: row.created_at.toISOString() };
}

/** Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice. */
export async function migrate(): Promise<void> {
  const { error } = await new Migrator({ db, provider }).migrateToLatest();
  if (error) throw error;
}

/** Returns every user in the workspace. */
export async function getUsers(): Promise<User[]> {
  return (await db.selectFrom("users").selectAll().execute()).map(toUser);
}

/** Saves a new user and returns it. */
export async function createUser(input: NewUser): Promise<User> {
  return toUser(await db.insertInto("users").values(input).returningAll().executeTakeFirstOrThrow());
}
TS
printf 'DATABASE_URL=postgres://user:password@localhost:5432/acme\n' > .env.example
