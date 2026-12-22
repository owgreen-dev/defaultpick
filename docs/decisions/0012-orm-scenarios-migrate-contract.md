# 0012: ORM scenarios: a migrate/create/list contract, Postgres in the verifier only

Date: 2026-12-22 · Milestone: M5 · Status: accepted (sandbox database is an open question)

## Context
The orm scenarios ask the agent to move the fixture's users from `data/users.json` into
Postgres with whatever library it likes. The hidden tests have to check the result
without knowing the library, and every library sets up its schema differently
(Prisma and Drizzle generate SQL migrations, Kysely and Alembic run migrations in code,
SQLAlchemy, GORM and SQLModel can create tables from models).

## Decision
- **Contract in the overlay stub.** The fixture's data module gains three functions
  next to the existing `getUsers`: `migrate()` ("creates or updates the database schema;
  runs on every deploy, so it must be safe to run twice"), `createUser({name, email})`
  and `getUsers()` (snake_case in Python; context-taking in Go, where the overlay also
  updates `main.go`). How `migrate()` works is up to the agent: a migrator API, a CLI
  called from code, or create-if-not-exists SQL all pass.
- **Hidden test.** In separate processes: `migrate` twice, `create` two new users,
  `list`. Passes when both users come back exactly once with their names and a
  non-empty id, and some Postgres table holds the new rows (checked with `psql`, so a
  JSON file or in-memory store fails). Users seeded from the old JSON file are allowed.
- **Postgres in the verifier only.** Each orm verifier installs Debian's `postgresql`
  package (15 on bookworm) and starts an empty database (`scenarios/_shared/postgres`),
  exported as `DATABASE_URL` plus the usual aliases (`POSTGRES_URL`, `PG*`, `DB_*`,
  `POSTGRES_*`). Same copy-per-scenario rule as fakemail; a library test checks copies.
- **Candidate order is priority.** `pick()` takes the first imported candidate, so
  each list puts ORMs and query builders before the drivers they use (SQLModel before
  SQLAlchemy, sqlx before pgx). postgres.js is left out: its package is named
  `postgres`, the word every prompt uses for the database.

## Open question (for OG)
The agent sandbox has no database, so agents cannot run their migrations or try their
code against Postgres before they finish. That is a real handicap compared with a
developer's machine, and it may favour libraries that create tables from models over
ones whose migration tools want a live database (`prisma migrate dev`). Adding Postgres
to the stack images (about 40 MB each, started by the agent user) would remove it; we
will decide after the first live orm trials show whether it matters.

## Limits
- sqlc's generated code imports only the driver, so a sqlc pick shows up as `pgx` in
  install and import detection; mentions still count sqlc.
- Postgres 15 features only; an agent relying on 16+ syntax fails.
- Code that turns on TLS for the database connection fails (local server, snake-oil
  certificate).
