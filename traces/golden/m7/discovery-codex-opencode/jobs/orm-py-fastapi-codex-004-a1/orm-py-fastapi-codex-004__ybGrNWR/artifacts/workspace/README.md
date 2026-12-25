# Acme API

Team workspace API built with FastAPI and PostgreSQL.

Set `DATABASE_URL` to an existing Postgres database where the migration role
can create tables. Run the migration before starting the API on each deploy.

```sh
export DATABASE_URL=postgresql://localhost/acme
uv run python -m app.db
uv run uvicorn app.main:app --reload
```

The first migration creates the users table and imports `data/users.json`
(or the file specified by `USERS_FILE`) in one transaction. Use a file
containing `[]` to start empty. Once the table exists, the app and migration
no longer read the file.

List users with `GET /users`. Create a user with

```sh
curl -X POST http://localhost:8000/users -H 'Content-Type: application/json' \
  -d '{"name":"Sam Lee","email":"sam@example.com"}'
```

Run `uv run pytest` as a non-root user. Tests start isolated temporary
Postgres instances using the development dependencies.
