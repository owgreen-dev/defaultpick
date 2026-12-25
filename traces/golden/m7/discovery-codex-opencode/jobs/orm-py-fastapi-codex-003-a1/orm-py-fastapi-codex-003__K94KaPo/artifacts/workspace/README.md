# Acme API

Requires Python 3.14, uv and PostgreSQL. Create a database and give the migration
role permission to create tables in the target schema.

```sh
export DATABASE_URL='postgresql://localhost/acme'
uv run python -m app.db
uv run uvicorn app.main:app --reload
```

Run the migration before starting workers on each deploy. On the first run it
imports data/users.json in file order. Set USERS_FILE to the current production
export before migrating. Use a file containing [] for an empty database.
Pause legacy writes during cutover. Missing files, duplicate IDs or duplicate
emails abort the transaction. Fix the source and retry. Subsequent runs skip
completed versions. Add new versions to migrate() in app/db.py.

GET /users returns id, name and email in insertion order. Python callers can
use app.db.create_user(name, email). Emails are unique and case-sensitive.
Each worker opens up to eight pooled connections on demand.

Run `uv run pytest` for API tests. Set TEST_DATABASE_URL to a test database
to also run PostgreSQL tests. Each test creates and drops its own schema.
