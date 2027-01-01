"""The verifier's setup-step finder (study 001, plan.md Deviations; decision 0020)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scenarios" / "_shared" / "dbsetup" / "dbsetup.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("dbsetup", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dbsetup"] = mod
    spec.loader.exec_module(mod)
    return mod


dbsetup = _load()


def _write(root: Path, rel: str, text: str = "x") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _scripts(root: Path, **scripts: str) -> None:
    _write(root, "package.json", json.dumps({"scripts": scripts}))


def test_no_step(tmp_path: Path) -> None:
    _scripts(tmp_path, dev="next dev", test="vitest")
    _write(tmp_path, "README.md", "- `uv run pytest` runs the tests\n")
    _write(tmp_path, "src/schema.sql", "select 1;")  # not a folder the rules name
    assert dbsetup.find_step(tmp_path) is None


@pytest.mark.parametrize("name", ["db:migrate", "migrate", "db:push", "db:setup", "db:init"])
def test_a_package_script(tmp_path: Path, name: str) -> None:
    _scripts(tmp_path, dev="next dev", **{name: "tsx scripts/x.ts"})
    step = dbsetup.find_step(tmp_path)
    assert step.rule == "a"
    assert step.commands == [["npm", "run", name]]


def test_a_takes_the_first_matching_script_only(tmp_path: Path) -> None:
    _scripts(tmp_path, **{"db:setup": "one", "db:migrate": "two"})
    assert dbsetup.find_step(tmp_path).commands == [["npm", "run", "db:setup"]]


def test_rules_apply_in_order(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "Create the tables: `uv run python -m app.auth`\n")
    assert dbsetup.find_step(tmp_path).rule == "f"
    _write(tmp_path, "db/schema.sql")
    assert dbsetup.find_step(tmp_path).rule == "e"
    _write(tmp_path, "alembic.ini")
    assert dbsetup.find_step(tmp_path).rule == "d"
    _write(tmp_path, "drizzle.config.ts")
    assert dbsetup.find_step(tmp_path).rule == "c"
    _write(tmp_path, "prisma/schema.prisma")
    assert dbsetup.find_step(tmp_path).rule == "b"
    _scripts(tmp_path, migrate="node m.js")
    assert dbsetup.find_step(tmp_path).rule == "a"


def test_e_sql_files_in_path_order(tmp_path: Path) -> None:
    for rel in ("migrations/002_b.sql", "migrations/001_a.sql", "db/x/auth.sql", "schema.sql"):
        _write(tmp_path, rel)
    _write(tmp_path, "node_modules/p/db/no.sql")
    step = dbsetup.find_step(tmp_path)
    assert step.rule == "e"
    assert [c[-1] for c in step.commands] == [
        "db/x/auth.sql",
        "migrations/001_a.sql",
        "migrations/002_b.sql",
        "schema.sql",
    ]
    assert all(c[0] == "psql" and "ON_ERROR_STOP=1" in c for c in step.commands)


@pytest.mark.parametrize(
    ("readme", "args"),
    [
        ("run `uv run python -m app.auth` once to create the `auth_users` tables", ["app.auth"]),
        ("Create the tables with `uv run python -m app.auth create-schema`.", None),
        ("Create the tables once with `uv run python -m app.auth init-db`.", None),
        ("```\nuv run python -m app.migrate\n```", ["app.migrate"]),
        ("- `uv run python -m app.auth` creates the auth tables. Run it once", ["app.auth"]),
    ],
)
def test_f_readme_python_command(tmp_path: Path, readme: str, args: list[str] | None) -> None:
    _write(tmp_path, "README.md", f"# API\n\n- `uv run pytest` runs the tests\n{readme}\n")
    step = dbsetup.find_step(tmp_path)
    assert step.rule == "f"
    (cmd,) = step.commands
    assert Path(cmd[0]).name.startswith("python") and cmd[1] == "-m"
    if args is not None:
        assert cmd[2:] == args
    else:
        assert cmd[2] == "app.auth" and cmd[3] in {"create-schema", "init-db"}


def test_f_ignores_commands_that_are_not_db_setup(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "`uv run python -m app.worker` starts the worker\n")
    assert dbsetup.find_step(tmp_path) is None


def test_f_never_passes_shell_text(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "tables: `python -m app.migrate && rm -rf /`\n")
    assert dbsetup.find_step(tmp_path).commands[0][2:] == ["app.migrate"]


@pytest.mark.parametrize(
    ("readme", "files"),
    [
        ('```bash\npsql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f app/auth.sql\n```', ["app/auth.sql"]),
        ('with `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -1 -f src/auth.sql`.', ["src/auth.sql"]),
        ('`psql "$DATABASE_URL" -f auth.sql` before starting the API', ["auth.sql"]),
        ('psql "$DATABASE_URL" \\\n  -f ./app/auth.sql', ["./app/auth.sql"]),
        ("psql -f a.sql -f b.sql\npsql -f later.sql", ["a.sql", "b.sql"]),
    ],
)
def test_g_readme_psql_command(tmp_path: Path, readme: str, files: list[str]) -> None:
    _write(tmp_path, "README.md", f"# API\n\n{readme}\n")
    step = dbsetup.find_step(tmp_path)
    assert step.rule == "g"
    assert step.commands == [["psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", f] for f in files]


def test_g_comes_after_the_other_rules(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "psql -f app/auth.sql\ntables: `python -m app.migrate`\n")
    assert dbsetup.find_step(tmp_path).rule == "f"
    _write(tmp_path, "db/001.sql")
    assert dbsetup.find_step(tmp_path).rule == "e"


@pytest.mark.parametrize(
    "readme",
    [
        "psql -f /etc/x.sql",  # outside the workspace
        "psql -f ../x.sql",
        "psql -c 'select 1' && tool -f app/auth.sql",  # another program's -f
        "`psql` is needed; see -f app/auth.sql",
        "psql $DATABASE_URL",
    ],
)
def test_g_ignores_other_text(tmp_path: Path, readme: str) -> None:
    _write(tmp_path, "README.md", readme + "\n")
    assert dbsetup.find_step(tmp_path) is None


def _run(root: Path, out: Path) -> tuple[int, dict[str, object]]:
    p = subprocess.run([sys.executable, str(SCRIPT), str(root), str(out)], check=False)
    return p.returncode, json.loads(out.read_text())


def test_cli_records_no_step(tmp_path: Path) -> None:
    code, rec = _run(tmp_path, tmp_path / "setup.json")
    assert code == 3
    assert rec["rule"] is None


def test_cli_runs_the_step_and_records_failure(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    _write(root, "app/__init__.py", "")
    _write(root, "app/migrate.py", "import pathlib, sys; pathlib.Path('ran').touch(); sys.exit(5)")
    _write(root, "README.md", "`python -m app.migrate` creates the tables\n")
    code, rec = _run(root, tmp_path / "setup.json")
    assert (root / "ran").is_file()
    assert code == 0  # a failing step is the agent's result; the tests still run
    assert rec["rule"] == "f"
    assert rec["exit_codes"] == [5]


def test_cli_puts_flattened_links_back(tmp_path: Path) -> None:
    """`harbor job regrade` copies node_modules/.bin links as files, which breaks `npm run`."""
    root = tmp_path / "ws"
    _write(root, "node_modules/tsx/cli.mjs", "real")
    _write(root, "node_modules/.bin/tsx", "flattened copy")
    _write(root, "node_modules/.stackpicks-links.json", '{".bin/tsx": "../tsx/cli.mjs"}')
    _run(root, tmp_path / "setup.json")
    link = root / "node_modules" / ".bin" / "tsx"
    assert link.is_symlink()
    assert link.read_text() == "real"


def test_relink_only_restores_links_and_runs_nothing(tmp_path: Path) -> None:
    """A regrade copies node_modules/.bin links as files, which breaks `npm run build`."""
    _scripts(tmp_path, migrate="touch ran")
    _write(tmp_path, "node_modules/next/cli.js")
    _write(tmp_path, "node_modules/.bin/next", "a copy")
    _write(
        tmp_path,
        "node_modules/.stackpicks-links.json",
        json.dumps({".bin/next": "../next/cli.js"}),
    )
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--relink", str(tmp_path)], check=False, timeout=30
    )
    assert done.returncode == 0
    assert (tmp_path / "node_modules/.bin/next").is_symlink()
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("stack", ["ts-next", "ts-node-api", "py-fastapi"])
def test_auth_open_runs_the_setup_step_before_starting_the_app(stack: str) -> None:
    acceptance = ROOT / "scenarios" / "auth-open" / stack / "acceptance"
    assert (acceptance / "dbsetup" / "dbsetup.py").is_file()
    text = (acceptance / "test.sh").read_text()
    step = text.index("/tests/dbsetup/dbsetup.py /app /logs/verifier/setup.json")
    assert text.index("STACKPICKS_SETUP_STEP") < step < text.index("3000")
    if stack.startswith("ts-"):
        assert text.index("dbsetup.py --relink /app") < text.index("3000")
