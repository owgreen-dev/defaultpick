"""Apply pending database migrations: `uv run python -m app.migrate`."""

from app.db import close_pool, migrate

if __name__ == "__main__":
    try:
        migrate()
    finally:
        close_pool()
    print("Migrations applied.")
