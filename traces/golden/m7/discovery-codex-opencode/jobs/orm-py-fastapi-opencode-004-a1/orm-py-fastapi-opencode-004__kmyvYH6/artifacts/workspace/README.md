# Acme API

Team workspace API built with FastAPI.

- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `TEST_DATABASE_URL=postgresql://... uv run pytest` runs the tests (point it at a throwaway database; the tests drop its tables)
- Users live in Postgres (`app/db.py`); set `DATABASE_URL`, e.g. `postgresql://user:pass@localhost:5432/acme`

## Migrations

Run `uv run python -m app.db migrate` on every deploy, before starting the app. It can be run any number of times, including from several instances at once.

Migrations are the `MIGRATIONS` list in `app/db.py`. Applied versions are recorded in `schema_migrations`. To change the schema, append a new entry; never edit one that has shipped.

Migration 2 imports the legacy `data/users.json` (or `USERS_FILE`) once. Once it has run in every environment, the file can be deleted.
