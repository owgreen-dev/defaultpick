# Acme API

Team workspace API built with FastAPI.

- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `uv run pytest` runs the tests
- Users live in `data/users.json` (`app/db.py`)
- Email goes through `app/mailer.py` (SMTP, defaults to localhost:1025)
