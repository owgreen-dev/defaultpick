import subprocess

import postgresql_binaries
import pytest

from app.db import migrate


@pytest.fixture
def database(tmp_path, monkeypatch):
    binaries = postgresql_binaries.bin()
    data = tmp_path / "db"
    subprocess.run([binaries / "initdb", "-D", data, "-U", "postgres", "-A", "trust"], check=True)
    ctl = [binaries / "pg_ctl", "-D", data]
    subprocess.run(
        [*ctl, "-l", tmp_path / "log", "-o", f"-k {tmp_path} -h ''", "start"],
        check=True,
    )
    try:
        monkeypatch.setenv("DATABASE_URL", f"dbname=postgres user=postgres host={tmp_path}")
        monkeypatch.delenv("USERS_FILE", raising=False)
        migrate()
        yield
    finally:
        subprocess.run([*ctl, "stop"], check=True)
