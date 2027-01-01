"""Scenario fixtures: a shared base repo plus the scenario's own overlay (schema v3)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError

from defaultpick.fixture import scenario_fixture
from defaultpick.plan import expand
from defaultpick.scenarios import compile_task
from defaultpick.schemas import Scenario, load_scenario

ROOT = Path(__file__).resolve().parent.parent

BASE = """
schema_version: 3
id: email/ts-next
category: email
stack: ts-next
fixture: fixtures/base
overlay: overlay/
mode: discovery
prompts: [{ id: p1, text: "Send a welcome email." }]
personas: [terse]
web: on
candidates: [{ name: resend, ecosystem: npm }]
acceptance: { dir: acceptance/ }
"""


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _repo(tmp_path: Path, overlay: bool = True) -> tuple[Path, Scenario]:
    repo = tmp_path / "repo"
    _write(repo, "fixtures/base/package.json", '{"name": "acme"}')
    _write(repo, "fixtures/base/app/page.tsx", "export default 1;")
    scen = repo / "scenarios" / "email" / "ts-next"
    text = BASE if overlay else BASE.replace("overlay: overlay/\n", "")
    _write(scen, "scenario.yaml", text)
    if overlay:
        _write(scen, "overlay/lib/email/welcome.ts", "export async function sendWelcome() {}")
        _write(scen, "overlay/package.json", '{"name": "acme", "dependencies": {}}')
    return repo, load_scenario(scen)


def test_v3_overlay_parses_and_older_versions_still_load(tmp_path: Path) -> None:
    _, s = _repo(tmp_path)
    assert s.overlay == "overlay/"
    v2 = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
    assert v2.schema_version in (2, 3)


def test_overlay_must_stay_inside_the_scenario(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        Scenario.model_validate(
            {**_repo(tmp_path)[1].model_dump(), "overlay": "../../../fixtures/base"}
        )


def test_no_overlay_is_the_base_fixture(tmp_path: Path) -> None:
    repo, s = _repo(tmp_path, overlay=False)
    assert scenario_fixture(s, repo) == repo / "fixtures" / "base"


def test_overlay_adds_and_replaces_files(tmp_path: Path) -> None:
    repo, s = _repo(tmp_path)
    merged = scenario_fixture(s, repo)
    files = sorted(p.relative_to(merged).as_posix() for p in merged.rglob("*") if p.is_file())
    assert files == ["app/page.tsx", "lib/email/welcome.ts", "package.json"]
    assert "dependencies" in (merged / "package.json").read_text()
    assert (repo / "fixtures" / "base" / "package.json").read_text() == '{"name": "acme"}'


def test_merged_fixture_is_cached_by_content(tmp_path: Path) -> None:
    repo, s = _repo(tmp_path)
    first = scenario_fixture(s, repo)
    assert scenario_fixture(s, repo) == first
    _write(s.root, "overlay/lib/email/welcome.ts", "export async function sendWelcome() { 1 }")
    second = scenario_fixture(s, repo)
    assert second != first
    (s.root / "overlay" / "lib" / "email" / "welcome.ts").unlink()
    third = scenario_fixture(s, repo)
    assert not (third / "lib" / "email" / "welcome.ts").exists()


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text() for p in root.rglob("*") if p.is_file()}


def test_cached_fixture_missing_files_is_rebuilt(tmp_path: Path) -> None:
    # macOS purges files under $TMPDIR it thinks are stale and leaves the folders, so a
    # cached merged fixture can exist but be missing files (found 2026-12-25: data/users.json
    # gone, the leak check then flagged clean golden traces).
    repo, s = _repo(tmp_path)
    first = scenario_fixture(s, repo)
    want = _tree(first)
    (first / "lib" / "email" / "welcome.ts").unlink()
    (first / "app" / "page.tsx").unlink()
    again = scenario_fixture(s, repo)
    assert _tree(again) == want


def test_cached_fixture_with_changed_or_extra_files_is_rebuilt(tmp_path: Path) -> None:
    repo, s = _repo(tmp_path)
    first = scenario_fixture(s, repo)
    want = _tree(first)
    (first / "package.json").write_text("{}")
    (first / "stray.txt").write_text("x")
    assert _tree(scenario_fixture(s, repo)) == want


def test_compiled_task_starts_from_the_merged_fixture(tmp_path: Path) -> None:
    repo, s = _repo(tmp_path)
    _write(repo, "images/ts-next/Dockerfile", "FROM scratch\n")
    _write(s.root, "acceptance/test.sh", "exit 0\n")
    _write(repo, "scenarios/_personas/terse.md", "{prompt}\n")
    trial = expand([s], ["claude-code"], trials=1, seed=1)[0]
    app = compile_task(s, trial, tmp_path / "t", repo_root=repo) / "environment" / "app"
    assert (app / "lib" / "email" / "welcome.ts").is_file()
    assert (app / "app" / "page.tsx").is_file()
    assert "dependencies" in (app / "package.json").read_text()


@pytest.mark.parametrize("damaged", [False, True])
def test_trials_starting_together_share_one_copy(tmp_path: Path, damaged: bool) -> None:
    """One trial must not replace the copy another is already reading (12 of 35 tasks lost a
    trial to this on 2026-12-31)."""
    repo, s = _repo(tmp_path)
    for n in range(40):  # enough files that the builds overlap
        _write(s.root, f"overlay/lib/f{n}.ts", "x")
    n_trials = 8
    with ThreadPoolExecutor(n_trials) as pool:
        for round_ in range(10):
            _write(s.root, "overlay/lib/round.ts", f"{tmp_path} {round_}")
            if damaged:
                (scenario_fixture(s, repo) / "lib" / "f0.ts").unlink()
            barrier = threading.Barrier(n_trials)

            def start(_: int, barrier: threading.Barrier = barrier) -> int:
                barrier.wait()
                return scenario_fixture(s, repo).stat().st_ino

            assert len(set(pool.map(start, range(n_trials)))) == 1
