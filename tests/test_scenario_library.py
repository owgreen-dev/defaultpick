"""Checks every scenario in scenarios/ against the M5 library rules.

These are static checks on the files. The behavioural acceptance (references pass the
hidden tests, the untouched fixture fails them) runs through Harbor's oracle agent.
"""

import re
from pathlib import Path

import pytest

from defaultpick.schemas import Scenario, load_scenario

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


@pytest.mark.parametrize("start", sorted(SHARED.glob("*/start.sh")), ids=lambda p: p.parent.name)
def test_a_fake_that_is_not_ready_stops_the_verifier(start: Path) -> None:
    # test.sh sources start.sh, so `exit 1` ends it with no reward: the trial is then an
    # infrastructure error, never the agent's failure (study 001, plan.md Deviations).
    text = start.read_text()
    blocks = re.findall(r"^([^\n]*<<'PY'[^\n]*)\n(.*?)^PY$", text, re.M | re.S)
    waiting = [head for head, body in blocks if "not ready" in body]
    assert len(waiting) == text.count("not ready: {e}")
    for head in waiting:
        assert head.endswith("<<'PY' || exit 1"), head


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


_APP_PORT = re.compile(r"(?:APP_URL=https?://127\.0\.0\.1:|\bPORT=|--port )(\d{2,5})\b")
_NUMBER = re.compile(r"(?<![\w.:-])(\d{4,5})(?![\w.-])|127\.0\.0\.1[:/](\d{2,5})\b")


def _service_ports(start: Path) -> set[int]:
    """Every port-like number a shared service's start.sh mentions (listens or waits on)."""
    text = start.read_text()
    return {int(a or b) for a, b in _NUMBER.findall(text)}


def test_shared_services_leave_the_app_port_free(scenario: Scenario) -> None:
    """A stand-in on the app's port answers the readiness probe in its place (the
    cachestores Upstash shim on :8080 shadowed every go-chi app, 2026-12-22)."""
    test_sh = scenario.root / scenario.acceptance.dir / "test.sh"
    app_ports = {int(p) for p in _APP_PORT.findall(test_sh.read_text())}
    if not app_ports:
        pytest.skip("the hidden test calls the code directly; no app server")
    for name in scenario.acceptance.services:
        start = SHARED / name / "start.sh"
        if not start.is_file():
            continue  # a helper (envfill), not a server
        clash = app_ports & _service_ports(start)
        assert not clash, f"service {name} uses app port(s) {sorted(clash)}"


@pytest.mark.parametrize(
    "test_sh",
    sorted((ROOT / "scenarios").glob("*/go-chi/acceptance/test.sh")),
    ids=lambda p: p.parts[-4],
)
def test_go_verifiers_that_build_the_app_skip_vcs_stamping(test_sh: Path) -> None:
    """/app is a git checkout owned by another user in the verifier, so `go build` there
    fails with "error obtaining VCS status" unless stamping is off (2026-12-22)."""
    text = test_sh.read_text()
    app_builds = [
        line
        for line in text.splitlines()
        if re.search(r"\bgo (build|run)\b", line) and "/tests/" not in line
    ]
    if not app_builds:
        pytest.skip("builds only the hidden checker under /tests")
    assert "-buildvcs=false" in text


# The pdf-generation stacks give agents a browser and Pango (decision in docs/prior-art/M5.md):
# the same marked block in the sandbox image and in the verifier, so what works in one works
# in the other.
_BROWSER_FILES = [
    "images/py-fastapi/Dockerfile",
    "images/ts-node-api/Dockerfile",
    "scenarios/pdf-generation/py-fastapi/acceptance/Dockerfile",
    "scenarios/pdf-generation/ts-node-api/acceptance/Dockerfile",
]
_BROWSER_BLOCK = re.compile(r"# >>> browsers\n(.*?)# <<< browsers\n", re.S)


def _browser_block(rel: str) -> str:
    m = _BROWSER_BLOCK.search((ROOT / rel).read_text())
    assert m, f"{rel} has no '# >>> browsers' block"
    return m.group(1)


@pytest.mark.parametrize("rel", _BROWSER_FILES)
def test_pdf_stacks_have_a_browser_and_pango(rel: str) -> None:
    block = _browser_block(rel)
    for needed in (
        "chromium",
        "libpango-1.0-0",
        "libpangoft2-1.0-0",
        "PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium",
        "PUPPETEER_SKIP_DOWNLOAD=true",
        "PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright",
        "--no-sandbox",
    ):
        assert needed in block, f"{rel}: {needed!r} missing from the browsers block"


def test_sandbox_and_verifier_browser_blocks_match() -> None:
    blocks = {rel: _browser_block(rel) for rel in _BROWSER_FILES}
    assert len(set(blocks.values())) == 1, "browsers blocks differ: " + ", ".join(blocks)


# --- base images ------------------------------------------------------------------------

_DOCKERFILES = sorted(
    p
    for p in [*ROOT.glob("scenarios/*/*/acceptance/Dockerfile"), *ROOT.glob("images/*/Dockerfile")]
    if "node_modules" not in p.parts
)
_FROM = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)", re.M)


@pytest.mark.parametrize("path", _DOCKERFILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_base_images_are_pinned_by_digest(path: Path) -> None:
    stages: set[str] = set()
    for m in _FROM.finditer(path.read_text()):
        image = m.group(1)
        line_end = path.read_text().find("\n", m.end())
        alias = re.search(r"\sAS\s+(\S+)", path.read_text()[m.start() : line_end], re.I)
        if image not in stages:
            assert "@sha256:" in image, f"{path.relative_to(ROOT)}: {image} is not pinned by digest"
        if alias:
            stages.add(alias.group(1))


# --- vector search: pgvector in the verifier ---------------------------------------------

_PGVECTOR_IMAGE = re.compile(
    r"^FROM pgvector/pgvector:[\w.-]+-pg15-bookworm@sha256:[0-9a-f]{64} AS pgvector$", re.M
)


@pytest.mark.parametrize("stack", ["py-fastapi", "ts-next"])
def test_vector_search_verifier_gets_pgvector_from_pinned_image(stack: str) -> None:
    # Debian bookworm has no pgvector package (it arrives in trixie), so the verifier
    # copies the extension from the official pgvector image built on the same Postgres 15.
    text = (ROOT / f"scenarios/vector-search/{stack}/acceptance/Dockerfile").read_text()
    assert "postgresql-15-pgvector" not in text
    assert _PGVECTOR_IMAGE.search(text)
    assert (
        "COPY --from=pgvector /usr/lib/postgresql/15/lib/vector.so /usr/lib/postgresql/15/lib/"
        in text
    )
    ext = "/usr/share/postgresql/15/extension/"
    assert f"COPY --from=pgvector {ext}vector* {ext}" in text


@pytest.mark.parametrize(
    "rel",
    [
        "go-chi/overlay/internal/db/db.go",
        "ts-next/overlay/lib/db.ts",
        "py-fastapi/overlay/app/db.py",
    ],
)
def test_orm_starter_code_says_each_function_is_called_on_its_own(rel: str) -> None:
    """The hidden test calls them without starting the app, so the agent must be told (0026)."""
    source = (ROOT / "scenarios" / "orm" / rel).read_text()
    text = " ".join(source.replace("//", " ").replace("*", " ").split())
    assert "each must work on its own, without the app running" in text
