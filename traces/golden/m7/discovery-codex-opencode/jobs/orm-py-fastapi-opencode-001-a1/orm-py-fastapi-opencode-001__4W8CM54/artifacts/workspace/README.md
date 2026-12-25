# Acme API

Team workspace API built with FastAPI.

- `uv run uvicorn app.main:app --reload` starts the API on http://localhost:8000
- `uv run pytest` runs the tests

## Database

Users are stored in PostgreSQL (13+). The data layer lives in `app/db.py`.

- `DATABASE_URL` (required), e.g. `postgresql://user:pass@localhost:5432/acme`
- `DATABASE_POOL_SIZE` (optional, default 10): max connections per process

Commands:

- `uv run python -m app.manage migrate` applies pending migrations. Run it on every deploy, before starting the app. It is safe to re-run and to run concurrently.
- `uv run python -m app.manage import-users [file]` imports the legacy `data/users.json` (one-off; safe to re-run).

### Migrations

Schema changes are plain SQL files in `app/migrations/`, applied in filename order and recorded in the `schema_migrations` table. To change the schema, add a new file (e.g. `0002_add_user_role.sql`). Never edit a migration that has already been deployed.

### Tests

Database tests need a disposable database. They drop and recreate tables, so they read `TEST_DATABASE_URL`, not `DATABASE_URL`:

```sh
TEST_DATABASE_URL=postgresql://localhost/acme_test uv run pytest
```

Without it, database tests are skipped.
