# Acme API

Team workspace API built with FastAPI.

- `export DATABASE_URL=postgresql://user:pass@localhost:5432/acme` points the app at Postgres
- `uv run python -m app.db` creates the schema and imports users from `data/users.json` (safe to re-run)
- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/acme_test uv run pytest` runs the tests (they wipe the `users` table in that database)
- Users live in the Postgres `users` table (`app/db.py`)
