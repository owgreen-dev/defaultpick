# Acme API

The FastAPI service uses PostgreSQL through Psycopg 3. Each worker opens up to
10 pooled connections on demand.

## Setup and deployment

Create a PostgreSQL database and set DATABASE_URL in the environment for both
the migration and the API. For example, with local PostgreSQL and peer authentication,

```sh
createdb acme
export DATABASE_URL=postgresql:///acme
uv run python -m app.db
uv run uvicorn app.main:app --reload
```

Run the migration before starting workers on every deploy. The first run needs
schema creation privileges and imports data/users.json. Set USERS_FILE to the
current workspace export before the first run if it differs from the bundled
sample. Pause legacy writes during cutover. A failed import rolls back the
schema and data together. Subsequent runs skip the completed import.

The API reads and writes only PostgreSQL. GET /users returns IDs, names and
emails in insertion order. GET /health checks the API process.

## Tests

Run `uv run pytest`. Database tests use temporary PostgreSQL servers via
the development dependency pgembed and ignore the configured database URL.
