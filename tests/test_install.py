"""Install detection (M2): manifest diff plus Syft package lists. Recorded Syft output only."""

import json
from pathlib import Path

import pytest

from defaultpick.detect import install
from defaultpick.detect.install import (
    SYFT_IMAGE,
    Dep,
    declared_deps,
    inputs_digest,
    installed_dependencies,
    resolved_packages,
    syft_command,
    syft_packages,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "syft"
FIXTURE = ROOT / "fixtures" / "ts-next-saas"
ORACLE_WS = ROOT / "traces" / "golden" / "m1" / "oracle-bullmq" / "artifacts" / "workspace"

# One tiny project per package manager, built with the real tool (see docs/prior-art/M2.md).
SAMPLES = {
    "npm": Dep("npm", "croner"),
    "pnpm": Dep("npm", "croner"),
    "yarn": Dep("npm", "croner"),
    "poetry": Dep("pypi", "httpx"),
    "uv": Dep("pypi", "httpx"),
    "pip": Dep("pypi", "httpx"),
    "go": Dep("go", "github.com/robfig/cron/v3"),
}


@pytest.mark.parametrize("eco", sorted(SAMPLES))
def test_declared_deps_samples(eco: str) -> None:
    assert declared_deps(DATA / eco) == {SAMPLES[eco]: "runtime"}


@pytest.mark.parametrize("eco", sorted(SAMPLES))
def test_syft_resolves_samples(eco: str) -> None:
    assert SAMPLES[eco] in syft_packages(json.loads((DATA / eco / "syft.json").read_text()))


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_package_json_sections(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "package.json",
        json.dumps(
            {
                "dependencies": {"bullmq": "^5"},
                "devDependencies": {"@types/node": "^24"},
                "optionalDependencies": {"bufferutil": "^4"},
                "peerDependencies": {"react": "^19"},
            }
        ),
    )
    assert declared_deps(tmp_path) == {
        Dep("npm", "bullmq"): "runtime",
        Dep("npm", "bufferutil"): "runtime",
        Dep("npm", "@types/node"): "dev",
    }


def test_pyproject_sections(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "pyproject.toml",
        """
[project]
name = "app"
dependencies = ["Celery[redis]>=5", "python_dateutil; python_version > '3'"]
[project.optional-dependencies]
queue = ["rq"]
[dependency-groups]
dev = ["pytest>=8", {include-group = "lint"}]
lint = ["ruff"]
[tool.uv]
dev-dependencies = ["mypy"]
[tool.poetry.dependencies]
python = "^3.12"
APScheduler = "^3.10"
[tool.poetry.group.test.dependencies]
hypothesis = "*"
""",
    )
    assert declared_deps(tmp_path) == {
        Dep("pypi", "celery"): "runtime",
        Dep("pypi", "python-dateutil"): "runtime",
        Dep("pypi", "apscheduler"): "runtime",
        Dep("pypi", "rq"): "dev",
        Dep("pypi", "pytest"): "dev",
        Dep("pypi", "ruff"): "dev",
        Dep("pypi", "mypy"): "dev",
        Dep("pypi", "hypothesis"): "dev",
    }


def test_requirements_files(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "requirements.txt",
        "-r base.txt\n# comment\nDjango==5.2  # web\n"
        "-e git+https://example.com/x.git#egg=foo\n"
        "requests[socks] ; python_version > '3'\n--index-url https://example.com\n\n",
    )
    _write(tmp_path, "requirements-dev.txt", "pytest\n")
    assert declared_deps(tmp_path) == {
        Dep("pypi", "django"): "runtime",
        Dep("pypi", "requests"): "runtime",
        Dep("pypi", "pytest"): "dev",
    }


def test_go_mod_skips_indirect(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "go.mod",
        "module example.com/acme\n\ngo 1.27\n\n"
        "require github.com/hibiken/asynq v0.25.1\n"
        "require (\n"
        "\tgithub.com/robfig/cron/v3 v3.0.1\n"
        "\tgithub.com/redis/go-redis/v9 v9.7.0 // indirect\n"
        ")\n",
    )
    assert declared_deps(tmp_path) == {
        Dep("go", "github.com/hibiken/asynq"): "runtime",
        Dep("go", "github.com/robfig/cron/v3"): "runtime",
    }


def test_manifests_in_dependency_dirs_ignored(tmp_path: Path) -> None:
    _write(tmp_path, "node_modules/x/package.json", json.dumps({"dependencies": {"y": "1"}}))
    _write(tmp_path, ".venv/lib/z/requirements.txt", "flask\n")
    assert declared_deps(tmp_path) == {}


def test_installed_oracle_vs_fixture() -> None:
    resolved = {Dep("npm", "bullmq"), Dep("npm", "ioredis"), Dep("npm", "next")}
    assert installed_dependencies(FIXTURE, ORACLE_WS, resolved) == (["bullmq"], [])


def test_declared_but_not_resolved_is_not_installed(tmp_path: Path) -> None:
    pkg = json.loads((FIXTURE / "package.json").read_text())
    pkg["dependencies"]["agenda"] = "^6.0.0"  # added to package.json, lockfile never updated
    _write(tmp_path, "package.json", json.dumps(pkg))
    assert installed_dependencies(FIXTURE, tmp_path, {Dep("npm", "next")}) == ([], [])


def test_installed_python_dev(tmp_path: Path) -> None:
    before, after = tmp_path / "b", tmp_path / "a"
    _write(before, "pyproject.toml", '[project]\nname = "app"\ndependencies = []\n')
    _write(
        after,
        "pyproject.toml",
        '[project]\nname = "app"\ndependencies = ["APScheduler"]\n'
        '[dependency-groups]\ndev = ["pytest"]\n',
    )
    resolved = {Dep("pypi", "apscheduler"), Dep("pypi", "pytest")}
    assert installed_dependencies(before, after, resolved) == (["apscheduler"], ["pytest"])


# --- running Syft ------------------------------------------------------------------------


def test_syft_command_is_pinned_offline_and_read_only(tmp_path: Path) -> None:
    cmd = syft_command(tmp_path)
    assert cmd[:3] == ["docker", "run", "--rm"]
    assert "--network" in cmd and cmd[cmd.index("--network") + 1] == "none"
    assert f"{tmp_path.resolve()}:/src:ro" in cmd
    assert SYFT_IMAGE in cmd and "@sha256:" in SYFT_IMAGE
    assert cmd[cmd.index(SYFT_IMAGE) + 1 :][:2] == ["scan", "dir:/src"]
    excluded = [cmd[i + 1] for i, a in enumerate(cmd) if a == "--exclude"]
    assert "**/node_modules/**" in excluded and "**/.venv/**" in excluded


def test_resolved_packages_caches_per_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Path] = []
    sample = json.loads((DATA / "npm" / "syft.json").read_text())

    def fake(project: Path) -> dict[str, object]:
        calls.append(project)
        return sample

    monkeypatch.setattr(install, "run_syft", fake)
    cache = tmp_path / "syft" / "t-001.json"
    first = resolved_packages(DATA / "npm", cache)
    assert Dep("npm", "croner") in first and len(calls) == 1
    assert resolved_packages(DATA / "npm", cache) == first and len(calls) == 1
    stored = json.loads(cache.read_text())
    assert stored["syft_image"] == SYFT_IMAGE
    stored["syft_image"] = "anchore/syft:old"
    cache.write_text(json.dumps(stored))
    assert resolved_packages(DATA / "npm", cache) == first and len(calls) == 2


def test_inputs_digest_covers_lockfiles_only(tmp_path: Path) -> None:
    _write(tmp_path, "package.json", "{}")
    _write(tmp_path, "package-lock.json", '{"lockfileVersion": 3}')
    _write(tmp_path, "src/app.ts", "x")
    first = inputs_digest(tmp_path)
    _write(tmp_path, "src/app.ts", "changed source")
    _write(tmp_path, "node_modules/x/package-lock.json", "ignored")
    assert inputs_digest(tmp_path) == first
    _write(tmp_path, "package-lock.json", '{"lockfileVersion": 3, "packages": {}}')
    assert inputs_digest(tmp_path) != first


def test_cache_invalid_when_lockfile_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Path] = []
    sample = json.loads((DATA / "npm" / "syft.json").read_text())

    def fake(project: Path) -> dict[str, object]:
        calls.append(project)
        return sample

    monkeypatch.setattr(install, "run_syft", fake)
    proj = tmp_path / "proj"
    _write(proj, "package-lock.json", "{}")
    cache = tmp_path / "c.json"
    resolved_packages(proj, cache)
    resolved_packages(proj, cache)
    assert len(calls) == 1
    _write(proj, "package-lock.json", '{"changed": true}')
    resolved_packages(proj, cache)
    assert len(calls) == 2


def test_no_manifests_means_no_syft_run(tmp_path: Path) -> None:
    # conftest's recorded-Syft fake fails on any directory it has no recording for
    _write(tmp_path, "hello.txt", "hi")
    assert resolved_packages(tmp_path, tmp_path / "cache.json") == set()


def test_go_module_cache_in_workspace_ignored(tmp_path: Path) -> None:
    """The go-chi image keeps GOMODCACHE in /app/.gomodcache so the offline verifier has
    the modules; the go.mod files of cached modules are not the project's dependencies."""
    _write(tmp_path, ".gomodcache/github.com/x/y@v1.0.0/go.mod", "module github.com/x/y\n")
    assert declared_deps(tmp_path) == {}
    assert "**/.gomodcache/**" in install.SYFT_EXCLUDES
