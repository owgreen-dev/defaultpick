# Acme API

Team workspace API built with FastAPI. Users are stored in Postgres (`app/db.py`).

## Configuration

- `DATABASE_URL` (required): Postgres connection string, e.g.
  `postgresql://acme:acme@localhost:5432/acme`

## Local development

```sh
docker compose up -d                      # Postgres with `acme` and `acme_test` databases
export DATABASE_URL=postgresql://acme:acme@localhost:5432/acme
uv run python -m app.migrate              # apply schema migrations
uv run python -m app.import_users         # optional: load data/users.json (idempotent)
uv run uvicorn app.main:app --reload      # API on http://localhost:8000
```

## Tests

Tests need a disposable Postgres database. Its `public` schema is **dropped** on every test:

```sh
TEST_DATABASE_URL=postgresql://acme:acme@localhost:5432/acme_test uv run pytest
```

Without `TEST_DATABASE_URL`, the tests are skipped.

## Deploying

Run `uv run python -m app.migrate` before starting the new app version. It is safe to
run on every deploy and from several instances at once (it holds a Postgres advisory lock).

The first time you deploy to an environment, also run `uv run python -m app.import_users`
to copy the existing `data/users.json` into Postgres. Users that already exist are skipped.

## Schema changes

Add a new file `app/migrations/NNNN_description.sql` (next number, applied in filename
order). Each file runs once, in its own transaction, and is recorded in `schema_migrations`.
Never edit a migration that has already been deployed. Add a new one instead.
