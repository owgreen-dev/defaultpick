# Acme API

Team workspace API built with FastAPI.

Users live in Postgres (`app/db.py`). The app reads the connection string from `DATABASE_URL`.

## Local setup

```sh
docker compose up -d                     # Postgres on localhost:5432 (creates `acme` and `acme_test`)
export DATABASE_URL=postgresql://acme:acme@localhost:5432/acme
uv run python -m app.db migrate          # create/update the schema
uv run python -m app.db import-json      # optional: load users from data/users.json
uv run uvicorn app.main:app --reload     # API on http://localhost:8000
```

## Tests

```sh
export TEST_DATABASE_URL=postgresql://acme:acme@localhost:5432/acme_test
uv run pytest
```

Tests that need Postgres are skipped when `TEST_DATABASE_URL` is unset. They truncate the
`users` table, so never point `TEST_DATABASE_URL` at a real database.

## Deploying

- Set `DATABASE_URL` in the environment.
- Run `uv run python -m app.db migrate` on every deploy, before starting the app. It is idempotent.
- `uv run python -m app.db import-json` copies the legacy `data/users.json` into Postgres. Run it once
  when moving an environment off the JSON file. Users that already exist (by id) are skipped.
