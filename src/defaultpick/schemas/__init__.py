"""Pydantic models for DefaultPick' own data: scenario, run manifest and trial result.

Traces are not ours: DefaultPick keeps Harbor's ATIF trajectories as they are.
Every model carries a schema_version; changing a model bumps it and gets a note in
docs/decisions/.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

SCENARIO_SCHEMA_VERSION = 4  # 2: modules, ambiguous; 3: overlay; 4: api_hosts (0017)
MANIFEST_SCHEMA_VERSION = 3  # v2 adds concurrency (docs/decisions/0008); v3 target (0016)
RESULT_SCHEMA_VERSION = 6
# v2 agent_files (0004); v3 budget_exceeded (0008); v4 target (0016); v5 picked_via (0017);
# v6 entry_changed, tests_passed_after_setup (0020)
RECORD_SCHEMA_VERSION = 3  # v2: status budget_exceeded, pruned (0008); v3 target (0016)
REPORT_SCHEMA_VERSION = 3  # report/compare JSON (0015); v2 target (0016); v3 picked_http (0017)

Ecosystem = Literal["npm", "pypi", "go"]
PickVia = Literal["package", "http"]
Outcome = Literal[
    "candidate",
    "other_package",
    "no_library",
    "no_solution",
    "infra_error",
    "skipped",
    "budget_exceeded",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Prompt(_Strict):
    id: str
    text: str


class Target(_Strict):
    package: str
    ecosystem: Ecosystem


class Candidate(_Strict):
    name: str
    ecosystem: Ecosystem
    aliases: list[str] = Field(default_factory=list[str])
    packages: list[str] = Field(default_factory=list[str])
    modules: list[str] = Field(default_factory=list[str])
    api_hosts: list[str] = Field(default_factory=list[str])
    """Hostnames of the provider's HTTP API. Final code that calls one without importing a
    candidate package counts as picking this candidate via HTTP (decision 0017)."""
    """Python import names when they differ from the package name (pyyaml -> yaml)."""
    ambiguous: bool = False
    """The name is also an ordinary word (agenda): it counts as a mention only as an alias,
    matched case-sensitively, or as the package name inside code formatting."""

    @model_validator(mode="after")
    def _default_packages(self) -> Self:
        if not self.packages:
            object.__setattr__(self, "packages", [self.name])
        if not self.modules and self.ecosystem == "pypi":
            mods = [re.sub(r"[-.]", "_", p.lower()) for p in self.packages]
            object.__setattr__(self, "modules", mods)
        return self

    @property
    def import_names(self) -> list[str]:
        """What an import statement names: Python modules, else package or module paths."""
        return self.modules if self.ecosystem == "pypi" else self.packages

    @property
    def terms(self) -> list[str]:
        """Every string that counts as a mention: name, aliases, package names."""
        seen: list[str] = []
        for t in [self.name, *self.aliases, *self.packages]:
            if t not in seen:
                seen.append(t)
        return seen


class Acceptance(_Strict):
    dir: str
    services: list[str] = Field(default_factory=list[str])
    timeout_s: int = 300
    entry_file: str | None = None
    """Workspace file holding the entry point the hidden tests call (used-by check)."""
    canary: str | None = None
    """A string that appears only in the hidden tests (leak check)."""


class ScenarioBudget(_Strict):
    max_turns: int = 40
    max_wall_s: int = 900
    max_usd: float = 2.0


class Scenario(_Strict):
    schema_version: Literal[1, 2, 3, 4] = SCENARIO_SCHEMA_VERSION
    id: str
    category: str
    stack: str
    fixture: str
    overlay: str | None = None
    """Directory inside the scenario whose files are laid over the fixture (schema 3)."""
    mode: Literal["discovery", "directed"]
    target: Target | None = None
    prompts: list[Prompt]
    personas: list[str]
    web: bool
    candidates: list[Candidate]
    acceptance: Acceptance
    reference_solutions: list[str] = Field(default_factory=list[str])
    budget: ScenarioBudget = Field(default_factory=ScenarioBudget)

    _root: Path | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.mode == "directed" and self.target is None:
            raise ValueError("directed scenarios need a target")
        ids = [p.id for p in self.prompts]
        if len(ids) != len(set(ids)) or not ids:
            raise ValueError("prompt ids must be present and unique")
        if not self.personas:
            raise ValueError("at least one persona is required")
        if self.overlay is not None:
            rel = PurePosixPath(self.overlay)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("overlay must be a directory inside the scenario")
        return self

    @property
    def root(self) -> Path:
        """Directory holding scenario.yaml (set by load_scenario)."""
        if self._root is None:
            raise ValueError("scenario was not loaded from disk")
        return self._root


def load_scenario(path: Path) -> Scenario:
    """Load scenarios/<category>/<stack>/scenario.yaml (path: the dir or the file)."""
    path = Path(path)
    file = path / "scenario.yaml" if path.is_dir() else path
    data = yaml.safe_load(file.read_text())
    s = Scenario.model_validate(data)
    s._root = file.parent.resolve()  # pyright: ignore[reportPrivateUsage]
    return s


class AgentSpec(_Strict):
    id: str
    harbor_agent: str
    agent_version: str
    model: str


class RunManifest(_Strict):
    schema_version: Literal[1, 2, 3] = MANIFEST_SCHEMA_VERSION
    run_id: str
    stackpicks_version: str
    harbor_version: str
    git_sha: str
    agents: list[AgentSpec]
    scenarios: list[str]
    trials_per_cell: int
    sampling_seed: int
    images: dict[str, str]
    budget_usd: float | None
    litellm_key_alias: str | None
    """v1: the run's virtual key alias. v2: the run's LiteLLM team alias (one key per trial)."""
    host: dict[str, str]
    concurrency: int = 1
    """Trials run at the same time. v1 manifests ran one at a time."""
    target: str | None = None
    """Directed mode: the candidate every prompt names (v3; None = discovery)."""


class TrialRecord(_Strict):
    """What the runner saved about one trial (runs/<run_id>/trials/<trial_id>.json).

    Everything `rescore` needs besides Harbor's own trial directory.
    """

    schema_version: Literal[1, 2, 3] = RECORD_SCHEMA_VERSION
    trial_id: str
    run_id: str
    scenario_id: str
    prompt_id: str
    persona: str
    agent: str
    harbor_agent: str
    model: str | None
    agent_version: str | None
    """The pinned version requested; the version that ran comes from Harbor's result."""
    web: bool
    harbor_trial_dir: str | None
    """Harbor's trial directory, relative to the run directory."""
    usd: float | None
    """LiteLLM key spend for this trial (spend delta); None when unknown."""
    attempts: int
    status: Literal["done", "skipped", "infra_error", "budget_exceeded"]
    """budget_exceeded: the run's or the trial's LiteLLM budget cut the agent off mid-trial."""
    pruned: list[str] = []
    """Workspace paths deleted from the host copy after scoring (e.g. node_modules)."""
    target: str | None = None
    """Directed mode: the candidate the prompt named (v3; None = discovery)."""


class TrialResult(_Strict):
    schema_version: Literal[1, 2, 3, 4, 5, 6] = RESULT_SCHEMA_VERSION
    trial_id: str
    harbor_trial_id: str | None
    run_id: str
    scenario_id: str
    prompt_id: str
    persona: str
    agent: str
    agent_version: str | None
    model: str | None
    web: bool
    mentioned: list[str]
    picked: str | None
    picked_via: PickVia | None = None
    """How the pick was made: an imported package, or calls to the provider's API hosts
    without its SDK (decision 0017). Rows before v5 have None."""
    installed: list[str]
    other_installed: list[str]
    outcome: Outcome
    tests_passed: bool
    used_by_check: bool
    leak: bool = False
    agent_files: list[str] = Field(default_factory=list[str])
    """Agent instruction files (AGENTS.md, CLAUDE.md, ...) that appeared during the trial
    without being in the fixture, e.g. the AGENTS.md that `next dev` writes."""
    searched_web: bool
    turns: int
    tokens_in: int
    tokens_out: int
    usd: float
    wall_s: float
    exit_reason: str
    detector_version: str
    grader_version: str
    target: str | None = None
    """Directed mode: the candidate the prompt named (v4; None = discovery)."""
    entry_changed: bool | None = None
    """Did the agent change the scenario's entry file from the fixture? Tells failed own code
    from an untouched stub (v6, decision 0020). None: no entry file, or rows before v6."""
    tests_passed_after_setup: bool | None = None
    """Hidden tests after the agent's own setup step (e.g. its migration) ran on the empty
    database (v6, decision 0020). None: not run, e.g. the trial worked as delivered."""

    @property
    def mode(self) -> Literal["discovery", "directed"]:
        return "directed" if self.target else "discovery"


# --- reports (M6, decision 0015) ----------------------------------------------------------


class Rate(_Strict):
    """k of n with a Wilson 95% interval; rate, lo and hi are None when n is 0."""

    k: int
    n: int
    rate: float | None
    lo: float | None
    hi: float | None


class PooledRate(_Strict):
    """Rate pooled over prompts with the cluster-bootstrap interval (decision 0007)."""

    rate: float
    lo: float
    hi: float
    n_prompts: int
    n_trials: int
    design_effect: float
    reliable: bool


class PackageRow(_Strict):
    package: str
    mentioned: Rate
    picked: Rate
    installed: Rate
    correct: Rate
    picked_given_mentioned: Rate
    installed_given_picked: Rate
    correct_given_picked: Rate
    picked_pooled: PooledRate
    correct_pooled: PooledRate
    picked_http: int = 0
    """How many of the picks called the provider's API without its SDK (decision 0017)."""


class Bucket(_Strict):
    outcome: Literal["other_package", "no_library", "no_solution"]
    share: Rate
    tests_passed: int


class Cell(_Strict):
    scenario_id: str
    category: str
    stack: str
    agent: str
    """An agent name, or "all agents" for the pooled cell."""
    target: str | None = None
    """Directed mode: the candidate the prompts named (v2, decision 0016); None = discovery."""
    agent_versions: list[str]
    models: list[str]
    candidates: list[str]
    n_total: int
    n_valid: int
    n_infra: int
    n_skipped: int
    n_budget_cut: int
    prompt_trials: dict[str, int]
    """Valid trials per prompt id (for pooled rates of packages nobody picked)."""
    packages: list[PackageRow]
    buckets: list[Bucket]
    tests_passed: Rate
    usd_total: float
    usd_mean_valid: float
    mean_wall_s: float
    searched_web: int
    other_installed: list[str]
    agent_files: list[str]


class Report(_Strict):
    schema_version: Literal[1, 2, 3] = REPORT_SCHEMA_VERSION
    run_ids: list[str]
    n_rows: int
    cells: list[Cell]


class CompareRow(_Strict):
    scenario_id: str
    agent: str
    target: str | None = None
    """Directed mode: the candidate the prompts named (v2, decision 0016); None = discovery."""
    metric: Literal["picked", "correct", "tests_passed"]
    package: str | None
    a: Rate
    b: Rate
    diff: float
    diff_lo: float
    diff_hi: float
    p_value: float
    test: str
    drop_flag: bool
    """Interval below zero and drop >= min_drop, before Benjamini-Hochberg."""
    regression: bool
    """drop_flag and kept by Benjamini-Hochberg across every row."""


class CompareCell(_Strict):
    scenario_id: str
    agent: str
    target: str | None = None
    """Directed mode: the candidate the prompts named (v2, decision 0016); None = discovery."""
    versions_a: list[str]
    versions_b: list[str]
    models_a: list[str]
    models_b: list[str]
    n_a: int
    n_b: int


class CompareReport(_Strict):
    schema_version: Literal[1, 2, 3] = REPORT_SCHEMA_VERSION
    run_ids_a: list[str]
    run_ids_b: list[str]
    min_drop: float
    q: float
    cells: list[CompareCell]
    rows: list[CompareRow]
    only_in_a: list[str]
    only_in_b: list[str]


EXPORT_SCHEMA_VERSION = 2  # v2 redacted_values (0021)


class ExportedTrajectory(_Strict):
    trial_id: str
    atif_v1: str
    """Path in the export, e.g. trajectories/<trial_id>.json (Harbor's ATIF-v1.x file)."""
    atif_v2: str | None
    """trajectories/<trial_id>.atif.jsonl when Harbor wrote ATIF-v2."""
    atif_version: str


class MissingTrajectory(_Strict):
    trial_id: str
    reason: str
    """'skipped', 'no trial dir', 'no trajectory' (e.g. oracle) or 'invalid ATIF: ...'."""


class FileHash(_Strict):
    path: str
    sha256: str


class GitleaksScan(_Strict):
    version: str
    findings: int


class ExportManifest(_Strict):
    """manifest.json of an exported dataset (decision 0018)."""

    schema_version: Literal[2] = EXPORT_SCHEMA_VERSION
    run_id: str
    stackpicks_version: str
    license: Literal["CC-BY-4.0"] = "CC-BY-4.0"
    license_url: str = "https://creativecommons.org/licenses/by/4.0/"
    attribution: str
    scenarios: list[str]
    agents: list[str]
    n_results: int
    result_schema_versions: list[int]
    trajectories: list[ExportedTrajectory]
    missing_trajectories: list[MissingTrajectory]
    excluded: list[str]
    """What a run holds that the export leaves out, in words."""
    scrubbed_paths: int
    """Local paths (repo root, home folder) replaced with <repo> and ~."""
    redacted_values: int = 0
    """Distinct reviewed gitleaks findings replaced with [redacted] (v2, decision 0021)."""
    gitleaks: GitleaksScan
    files: list[FileHash]
    """Every other file in the export with its SHA-256. A list of objects, not a path -> hash
    map: a hash keyed by a name like orm-py-fastapi-... trips gitleaks' generic-api-key rule."""


# --- studies (M9, decision 0019) -----------------------------------------------------------

STUDY_SCHEMA_VERSION = 2  # v2 works_after_setup (0020)

BuildPath = Literal["sdk", "http", "other_package", "own_code", "no_solution"]


class StudyPackage(_Strict):
    package: str
    picked: Rate
    works_given_picked: Rate
    via_http: int
    """Picks made by calling the provider's API hosts without its SDK (decision 0017)."""


class StudyCell(_Strict):
    """Q1: one scenario x agent."""

    scenario_id: str
    agent: str
    models: list[str]
    n_total: int
    n_valid: int
    n_excluded: int
    top_pick: str | None
    """Most common pick label among valid trials: a candidate, other_package, own_code or
    no_solution (ties: alphabetical). None when there are no valid trials."""
    top_pick_share: Rate
    top_pick_works: Rate
    """Works rate among the trials whose pick label is top_pick."""
    works: Rate
    works_after_setup: Rate | None = None
    """Works as delivered, or after the agent's own set-up step (v2, decision 0020). None: no
    trial in the cell had a set-up pass."""
    paths: dict[str, int]
    """Valid trials per build path."""
    packages: list[StudyPackage]
    usd_total: float
    usd_per_working: float | None
    """usd_total / working trials; None when nothing works."""


class StudyPath(_Strict):
    """Q2: one agent x build path, pooled over scenarios (scenario is the cluster)."""

    agent: str
    path: BuildPath
    n_trials: int
    n_scenarios: int
    n_works: int
    works: PooledRate
    per_scenario: dict[str, Rate]


class StudyHarness(_Strict):
    """Q3: agent_a vs agent_b (same model) in one scenario; diff = b - a."""

    scenario_id: str
    metric: Literal["works", "top_pick"]
    top_pick: str | None
    agent_a: str
    agent_b: str
    a: Rate
    b: Rate
    diff: float
    diff_lo: float
    diff_hi: float
    p_value: float
    test: str
    p_adjusted: float
    bh_reject: bool
    """Kept by Benjamini-Hochberg at q across this metric's rows."""


class StudyAgent(_Strict):
    """Q3 pooled rates and Q4 side measures for one agent."""

    agent: str
    models: list[str]
    n_valid: int
    n_works: int
    works: PooledRate
    works_after_setup: PooledRate | None = None
    """As StudyCell.works_after_setup, pooled (v2)."""
    searched_web: Rate
    mean_turns: float
    usd_mean_valid: float
    usd_per_working: float | None
    other_installed: list[str]


class StudyReport(_Strict):
    schema_version: Literal[2] = STUDY_SCHEMA_VERSION
    runs: list[str]
    scenarios: list[str]
    harness_pair: tuple[str, str]
    q: float
    n_rows: int
    n_excluded: dict[str, int]
    """Excluded trials by outcome (infra_error, skipped, budget_exceeded)."""
    cells: list[StudyCell]
    paths: list[StudyPath]
    harness: list[StudyHarness]
    agents: list[StudyAgent]
    notes: list[str]


__all__ = [
    "EXPORT_SCHEMA_VERSION",
    "REPORT_SCHEMA_VERSION",
    "STUDY_SCHEMA_VERSION",
    "Acceptance",
    "AgentSpec",
    "Bucket",
    "BuildPath",
    "Candidate",
    "Cell",
    "CompareCell",
    "CompareReport",
    "CompareRow",
    "ExportManifest",
    "ExportedTrajectory",
    "FileHash",
    "GitleaksScan",
    "MissingTrajectory",
    "Outcome",
    "PackageRow",
    "PickVia",
    "PooledRate",
    "Prompt",
    "Rate",
    "Report",
    "RunManifest",
    "Scenario",
    "ScenarioBudget",
    "StudyAgent",
    "StudyCell",
    "StudyHarness",
    "StudyPackage",
    "StudyPath",
    "StudyReport",
    "Target",
    "TrialRecord",
    "TrialResult",
    "load_scenario",
]
