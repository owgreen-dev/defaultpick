# Acme API

Team workspace API built with FastAPI and PostgreSQL. Use Python 3.14 and uv.

## Run locally

With a running PostgreSQL server and a local role that can create databases, run

```sh
createdb acme
export DATABASE_URL=postgresql:///acme
uv sync --locked
uv run python -m app.db
uv run uvicorn app.main:app --reload
```

Visit http://localhost:8000/users.

## Deploy

Set DATABASE_URL through your secret manager. Run `uv run python -m app.db`
before starting the API on every deploy. The migration role needs permission to
create tables in the target schema. Stop deployment if the command fails.

On first deploy, pause legacy writes, back up the JSON file and set USERS_FILE
to its path in the migration environment. The default is the bundled
`data/users.json` with three example users. For an empty database supply a
file containing `[]`. Verify the imported users before switching traffic.

The migration takes a PostgreSQL transaction lock and records applied versions
in acme_migrations. A failure rolls back the entire run. Correct the input and
retry. After import, subsequent deploys and API requests ignore the file.
Append new numbered functions to MIGRATIONS in app/db.py.

## Test

```sh
createdb acme_test
TEST_DATABASE_URL=postgresql:///acme_test uv run pytest
```

Database tests create and drop temporary schemas in the test database.
Without TEST_DATABASE_URL only the health check runs.
