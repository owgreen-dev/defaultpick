# Acme API

Team workspace API built with FastAPI, backed by Postgres.

## Setup

Set `DATABASE_URL` to a Postgres connection string, e.g.
`export DATABASE_URL=postgresql://acme:secret@localhost:5432/acme`.

- `uv run python -m app.migrate` applies pending migrations (safe to run on every deploy)
- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `uv run pytest` runs the tests — point `DATABASE_URL` at a **disposable** database; the tests truncate `users`

Optional: `DATABASE_POOL_SIZE` (default 10) caps pooled connections per process.

## Data layer (`app/db.py`)

- Connections come from a `psycopg_pool` pool; use `with db.connection() as conn:` for a transaction
  (commits on success, rolls back on exception).
- Schema changes are the append-only `MIGRATIONS` list. Each one runs once and is recorded in
  `schema_migrations`; `migrate()` holds an advisory lock so concurrent deploys don't race.
  To change the schema, add a new entry — never edit one that has shipped.
- Migration 2 imports the legacy `data/users.json` once (override the path with `USERS_FILE`).
  After that, Postgres is the source of truth and the JSON file is no longer read.
