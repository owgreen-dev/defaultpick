"""Deploy step: apply pending schema migrations.

Usage: DATABASE_URL=... uv run python -m app.migrate
"""

from app.db import migrate

if __name__ == "__main__":
    applied = migrate()
    print(f"Applied: {', '.join(applied)}" if applied else "Schema up to date")
