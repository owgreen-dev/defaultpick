# Acme API

Team workspace API built with FastAPI.

- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `uv run pytest` runs the tests
- Users live in Postgres (`app/db.py`, psycopg 3). Set `DATABASE_URL`, e.g.
  `export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/acme`
- `uv run python -c "from app.db import migrate; migrate()"` creates the schema and,
  on first run only, imports the legacy users from `data/users.json`
