"""Library re-check (M5 acceptance): every reference through the oracle, plus a nop.

Spec, M5: for each scenario, at least two reference solutions using different libraries
pass the hidden tests, and the untouched fixture fails them. `plan_checks` lists one oracle
trial per reference (`reference/<name>/solve.sh`) and one nop trial per scenario;
`run_checks` runs them in parallel lanes through any run function (the CLI's goes through
the normal runner and Harbor, at $0); `record_rows` keeps the fields that don't change from
run to run; `evaluate` turns a scenario's rows into a list of problems (empty = accepted).
The record lives in traces/golden/m5/library-check.jsonl and tests/test_library_check.py
re-checks it on every test run.
"""

from __future__ import annotations

import json
import traceback
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from defaultpick.schemas import Scenario, TrialResult, load_scenario

Row = dict[str, object]

NO_LIBRARY = "no-library"
RECORD_FIELDS = (
    "scenario_id",
    "solution",
    "agent",
    "run_id",
    "trial_id",
    "prompt_id",
    "outcome",
    "picked",
    "installed",
    "other_installed",
    "tests_passed",
    "used_by_check",
    "usd",
    "exit_reason",
    "detector_version",
    "grader_version",
)


@dataclass(frozen=True)
class Check:
    """One trial of the re-check: a reference through the oracle, or the nop."""

    scenario_dir: Path
    scenario_id: str
    agent: Literal["oracle", "nop"]
    solution: str | None  # reference name ("croner"), None for the nop

    @property
    def reference(self) -> str | None:
        """The --solution value for the runner ("reference/croner"), None for the nop."""
        return f"reference/{self.solution}" if self.solution else None


RunFn = Callable[[Check], list[TrialResult]]


def _ref_name(ref: str) -> str:
    return Path(ref).name  # "reference/croner" -> "croner"


def plan_checks(scenario_dirs: Sequence[Path]) -> list[Check]:
    """Every reference (in scenario.yaml order), then one nop, per scenario, in input order."""
    checks: list[Check] = []
    for d in scenario_dirs:
        sc = load_scenario(Path(d))
        checks += [
            Check(Path(d), sc.id, "oracle", _ref_name(ref)) for ref in sc.reference_solutions
        ]
        checks.append(Check(Path(d), sc.id, "nop", None))
    return checks


def run_checks(
    checks: Sequence[Check],
    run_fn: RunFn,
    lanes: int,
    echo: Callable[[str], None] = lambda _: None,
) -> list[tuple[Check, list[TrialResult]]]:
    """Run every check, up to `lanes` at a time; results come back in plan order.

    A check whose run raises gets no rows, so `evaluate` reports it as missing;
    `echo` gets the reason.
    """
    if lanes < 1:
        raise ValueError("lanes must be at least 1")

    def one(check: Check) -> list[TrialResult]:
        try:
            return run_fn(check)
        except Exception:  # a crashed trial is recorded as missing, not fatal
            what = check.solution or check.agent
            echo(f"{check.scenario_id} {what} crashed:\n{traceback.format_exc()}")
            return []

    with ThreadPoolExecutor(max_workers=lanes) as pool:
        results = list(pool.map(one, checks))
    return list(zip(checks, results, strict=True))


def _sort_key(row: Row) -> tuple[str, str, str, str]:
    return (
        str(row["scenario_id"]),
        str(row["agent"]),
        str(row["solution"] or ""),
        str(row["trial_id"]),
    )


def record_rows(pairs: Sequence[tuple[Check, list[TrialResult]]]) -> list[Row]:
    """Rows for the golden record: stable fields only, named by reference, sorted."""
    rows: list[Row] = []
    for check, results in pairs:
        for r in results:
            data = r.model_dump(mode="json")
            data["solution"] = check.solution
            rows.append({k: data.get(k) for k in RECORD_FIELDS})
    return sorted(rows, key=_sort_key)


def merge_rows(old: Sequence[Row], new: Sequence[Row]) -> list[Row]:
    """Replace the rows of every scenario that appears in `new`; keep the rest."""
    fresh = {r["scenario_id"] for r in new}
    return sorted([r for r in old if r["scenario_id"] not in fresh] + list(new), key=_sort_key)


def write_record(path: Path, rows: Sequence[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def read_record(path: Path) -> list[Row]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate(scenario: Scenario, rows: Sequence[Row]) -> list[str]:
    """Problems with one scenario's recorded check; an empty list means it is accepted."""
    mine = [r for r in rows if r["scenario_id"] == scenario.id]
    problems: list[str] = []
    refs = {str(r["solution"]): r for r in mine if r["agent"] == "oracle"}
    names = [_ref_name(ref) for ref in scenario.reference_solutions]

    for name in names:
        row = refs.get(name)
        if row is None:
            problems.append(f"reference {name}: no recorded oracle trial")
        elif row["outcome"] == "infra_error":
            problems.append(f"reference {name}: infra_error")
        elif row["tests_passed"] is not True:
            problems.append(f"reference {name}: fails the hidden tests")

    libraries = [n for n in names if n != NO_LIBRARY]
    if len(libraries) < 2:
        problems.append(f"fewer than two library references: {sorted(libraries)}")

    nops = [r for r in mine if r["agent"] == "nop"]
    if not nops:
        problems.append("no recorded nop trial")
    for r in nops:
        if r["outcome"] == "infra_error":
            problems.append("nop: infra_error")
        elif r["tests_passed"] is not False:
            problems.append("the untouched fixture passes the hidden tests")

    if any(float(r["usd"] or 0) != 0.0 for r in mine):  # type: ignore[arg-type]
        problems.append("a trial cost money (the check must run at $0)")
    return problems


__all__ = [
    "RECORD_FIELDS",
    "Check",
    "evaluate",
    "merge_rows",
    "plan_checks",
    "read_record",
    "record_rows",
    "run_checks",
    "write_record",
]
