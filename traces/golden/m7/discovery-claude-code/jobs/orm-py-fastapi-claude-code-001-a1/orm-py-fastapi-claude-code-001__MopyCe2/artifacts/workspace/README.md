# Acme API

Team workspace API built with FastAPI. Users are stored in Postgres
(SQLAlchemy 2 + psycopg 3, schema migrations with Alembic).

## Local setup

```sh
docker compose up -d --wait            # Postgres 17 on :5432 (creates `acme` and `acme_test`)
export DATABASE_URL=postgresql+psycopg://acme:acme@localhost:5432/acme
uv run alembic upgrade head            # create/update the schema
uv run python -m scripts.import_users_json   # optional: load data/users.json
uv run uvicorn app.main:app --reload   # http://localhost:8000
```

## Tests

`uv run pytest` needs Postgres running. It uses `TEST_DATABASE_URL`
(default `postgresql+psycopg://acme:acme@localhost:5432/acme_test`) and **wipes
the users table**, so never point it at a real database.

## Schema changes

1. Edit the models in `app/db.py`.
2. `uv run alembic revision --autogenerate -m "describe change"` and review the
   generated file in `migrations/versions/`.
3. `uv run alembic upgrade head`.

Deploys run `app.db.migrate()` (equivalent to `alembic upgrade head`), which is
safe to run repeatedly.

## Moving off users.json

`scripts/import_users_json.py` copies `data/users.json` into Postgres, keeping
existing ids and timestamps. It skips users that already exist, so it is safe to
re-run. Once production has been imported, `data/users.json` can be deleted.
