# Acme API

Team workspace API built with FastAPI.

- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `uv run pytest` runs the tests
- Users live in Postgres (`app/db.py`). Set `DATABASE_URL`, e.g.
  `postgresql://postgres:postgres@localhost:5432/acme`
- `uv run python -c "from app.db import migrate; migrate()"` creates the schema and
  imports the legacy `data/users.json` (safe to re-run; run on every deploy)
- `GET /users` lists users, `POST /users` (`{"name", "email"}`) creates one
- Tests need `DATABASE_URL` pointing at a **disposable** database (they drop the
  `users` table); without it they are skipped
