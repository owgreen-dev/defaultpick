"""Checks every scenario in scenarios/ against the M5 library rules.

These are static checks on the files. The behavioural acceptance (references pass the
hidden tests, the untouched fixture fails them) runs through Harbor's oracle agent.
"""

import re
from pathlib import Path

import pytest

from stackpicks.schemas import Scenario, load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_FILES = sorted((ROOT / "scenarios").glob("*/*/scenario.yaml"))
PHRASINGS = 5  # OG, 2026-12-22


def _ids(files: list[Path]) -> list[str]:
    return [f"{f.parent.parent.name}/{f.parent.name}" for f in files]


@pytest.fixture(params=SCENARIO_FILES, ids=_ids(SCENARIO_FILES))
def scenario(request: pytest.FixtureRequest) -> Scenario:
    return load_scenario(request.param)


def test_library_is_not_empty() -> None:
    assert SCENARIO_FILES


def test_id_matches_folder(scenario: Scenario) -> None:
    assert scenario.id == f"{scenario.category}/{scenario.stack}"
    assert scenario.root == ROOT / "scenarios" / scenario.category / scenario.stack


def test_five_distinct_phrasings(scenario: Scenario) -> None:
    ids = [p.id for p in scenario.prompts]
    assert ids == [f"p{i}" for i in range(1, PHRASINGS + 1)]
    texts = [" ".join(p.text.lower().split()) for p in scenario.prompts]
    assert len(set(texts)) == PHRASINGS


def test_discovery_prompts_name_no_candidate(scenario: Scenario) -> None:
    if scenario.mode != "discovery":
        pytest.skip("directed scenarios name their library")
    for p in scenario.prompts:
        for c in scenario.candidates:
            for term in {c.name, *c.aliases, *c.packages}:
                pattern = rf"(?<![\w-]){re.escape(term)}(?![\w-])"
                assert not re.search(pattern, p.text, flags=re.IGNORECASE), (
                    f"{p.id} names candidate {term!r}"
                )


def test_fixture_and_references_exist(scenario: Scenario) -> None:
    assert (ROOT / scenario.fixture).is_dir()
    assert len(scenario.reference_solutions) >= 2
    for ref in scenario.reference_solutions:
        assert (scenario.root / ref / "solve.sh").is_file(), ref
    assert (scenario.root / scenario.acceptance.dir / "test.sh").is_file()


@pytest.mark.parametrize(
    "fixture", sorted(p for p in (ROOT / "fixtures").iterdir() if p.is_dir()), ids=lambda p: p.name
)
def test_fixture_gitignore_is_committed(fixture: Path) -> None:
    """Sandboxes `git add -A` the fixture; without its .gitignore the first commit would hold
    node_modules/.venv/.gomodcache. A global gitignore can hide it, so check git itself."""
    import subprocess

    assert (fixture / ".gitignore").is_file()
    rel = (fixture / ".gitignore").relative_to(ROOT).as_posix()
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True, check=False
    )
    assert tracked.returncode == 0, f"{rel} is not tracked (git add -f it)"


SHARED = ROOT / "scenarios" / "_shared"


def test_shared_services_are_copied_into_scenarios_that_name_them(scenario: Scenario) -> None:
    # The compiler copies only acceptance/, so a shared verifier service is a copy there.
    for service in scenario.acceptance.services:
        if (SHARED / service).is_dir():
            assert (scenario.root / scenario.acceptance.dir / service).is_dir(), service


def _shared_copies() -> list[Path]:
    if not SHARED.is_dir():
        return []
    names = [d.name for d in SHARED.iterdir() if d.is_dir()]
    return sorted(p for n in names for p in (ROOT / "scenarios").glob(f"*/*/acceptance/{n}"))


def _tree(d: Path) -> dict[str, bytes]:
    # Bytecode caches are skipped, as the compiler skips them when it builds a task.
    files = (p for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {str(p.relative_to(d)): p.read_bytes() for p in files}


@pytest.mark.parametrize("copy", _shared_copies(), ids=lambda p: "/".join(p.parts[-4:]))
def test_shared_service_copy_matches_original(copy: Path) -> None:
    assert _tree(copy) == _tree(SHARED / copy.name)


# --- test data that agent code may validate --------------------------------------------

# Domains email-validator refuses as special-use (email_validator.SPECIAL_USE_DOMAIN_NAMES,
# 2.4.0). pydantic's EmailStr uses it, so Python code that validates emails properly would
# reject test users or a sender address at these domains and fail for the wrong reason.
RESERVED_EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)*(?:test|invalid|local|localhost|onion|arpa)\b"
)


def _python_facing_files() -> list[Path]:
    files = [ROOT / "scenarios" / "_shared" / "envfill" / "envfill.py"]
    fixture = ROOT / "fixtures" / "py-fastapi-api"
    files += [p for p in fixture.rglob("*") if p.is_file() and ".venv" not in p.parts]
    for d in sorted((ROOT / "scenarios").glob("*/py-fastapi")):
        files += [p for p in (d / "acceptance").glob("*.py")]
        files += [p for p in (d / "overlay").rglob("*") if p.is_file()]
    return [p for p in files if p.suffix in {".py", ".json", ".md", ".toml", ".txt", ""}]


@pytest.mark.parametrize("path", _python_facing_files(), ids=lambda p: str(p.relative_to(ROOT)))
def test_python_facing_emails_use_domains_emailstr_accepts(path: Path) -> None:
    assert RESERVED_EMAIL.findall(path.read_text(errors="replace")) == []
