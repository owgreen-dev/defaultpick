# Acme API

Team workspace API built with FastAPI.


## PostgreSQL setup

Provision an empty PostgreSQL database and set `DATABASE_URL` in the
migration and API environments. For local development with PostgreSQL running:

```sh
createdb acme
export DATABASE_URL=postgresql:///acme
uv run python -m app.db
uv run uvicorn app.main:app --reload
```

Run `uv run python -m app.db` before starting the API on each deploy.
The migration role needs permission to create tables. The first run imports
`data/users.json` (override with `USERS_FILE`) in file order. The import and
migration record commit together. On failure, fix the source and retry.
After success the API uses PostgreSQL exclusively and later deploys ignore
the file. Back up the source before cutover and verify `GET /users`.

## Tests

Set `TEST_DATABASE_URL` to a separate PostgreSQL database and run
`uv run pytest`. Each database test creates and drops its own schema.
Without this variable, PostgreSQL tests are skipped.
