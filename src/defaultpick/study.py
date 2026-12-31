"""Study 001 analysis: picked vs works, build paths, harness vs model (decision 0019).

The pre-registered plan is docs/studies/001-picked-vs-works/plan.md; the definitions here
follow it. Rates are Wilson (report.model.rate). Pooled rates use the M3 cluster bootstrap
with scenario as the cluster (report.model.pooled). Harness differences are Newcombe
intervals with Fisher's exact or the score test (stats), and Benjamini-Hochberg per metric.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from pydantic import ValidationError

from defaultpick.report.model import EXCLUDED, pooled, rate
from defaultpick.report.render import fmt_p, fmt_points, fmt_pooled, fmt_rate
from defaultpick.schemas import (
    BuildPath,
    Rate,
    Scenario,
    StudyAgent,
    StudyCell,
    StudyHarness,
    StudyPackage,
    StudyPath,
    StudyReport,
    TrialResult,
)
from defaultpick.stats import benjamini_hochberg, diff_test, newcombe_diff

PATHS: tuple[BuildPath, ...] = ("sdk", "http", "other_package", "own_code", "no_solution")
DIGITS = 4


class StudyError(ValueError):
    """Input the study can't analyse, with a message for the user."""


def _round(x: float) -> float:
    return round(float(x), DIGITS)


# --- input ---------------------------------------------------------------------------------


def load_runs(runs: Sequence[Path]) -> list[TrialResult]:
    """Result rows of each run directory (its results.jsonl)."""
    if not runs:
        raise StudyError("no runs given")
    seen: set[Path] = set()
    keys: set[tuple[str, str]] = set()
    rows: list[TrialResult] = []
    for run in runs:
        d = run.resolve()
        if d in seen:
            raise StudyError(f"{run} is given twice")
        seen.add(d)
        f = d / "results.jsonl"
        if not f.is_file():
            raise StudyError(f"no results.jsonl in {run}")
        before = len(rows)
        for i, line in enumerate(f.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            try:
                r = TrialResult.model_validate_json(line)
            except ValidationError as e:
                first = e.errors()[0]["msg"]
                raise StudyError(f"{f} line {i} is not a trial result: {first}") from e
            key = (r.run_id, r.trial_id)
            if key in keys:
                raise StudyError(f"trial {r.trial_id} of run {r.run_id} appears twice")
            keys.add(key)
            rows.append(r)
        if len(rows) == before:
            raise StudyError(f"no trials in {f}")
    return rows


# --- definitions (plan: "Definitions") -----------------------------------------------------


def build_path(r: TrialResult) -> BuildPath | None:
    """How a valid trial built the integration; None for excluded trials."""
    if r.outcome in EXCLUDED:
        return None
    if r.outcome == "candidate":
        return "http" if r.picked_via == "http" else "sdk"
    if r.outcome == "other_package":
        return "other_package"
    if r.outcome == "no_library":
        return "own_code"
    # Outcome no_solution covers every failed trial without a library. A changed entry file
    # means the agent wrote its own code and it failed (deviation 4, decision 0020); rows
    # before v6 (entry_changed None) can't tell, so they stay no_solution.
    if r.entry_changed:
        return "own_code"
    return "no_solution"


def works(r: TrialResult) -> bool:
    """Tests passed; a candidate pick must also be the code the tests exercised."""
    if r.outcome == "candidate":
        return r.tests_passed and r.used_by_check
    return r.tests_passed and r.outcome != "no_solution"


def works_after_setup(r: TrialResult) -> bool:
    """Works as delivered, or once the agent's own set-up step ran (plan, Deviations)."""
    return works(r) or r.tests_passed_after_setup is True


def _had_setup_pass(rows: Sequence[TrialResult]) -> bool:
    return any(r.tests_passed_after_setup is not None for r in rows)


def pick_label(r: TrialResult) -> str:
    """Pick label: the candidate, or the path for trials without a candidate."""
    if r.outcome == "candidate" and r.picked:
        return r.picked
    return build_path(r) or r.outcome


def _top(labels: Sequence[str]) -> str | None:
    counts = Counter(labels)
    if not counts:
        return None
    return min(counts, key=lambda lab: (-counts[lab], lab))


def _k(rows: Sequence[TrialResult], pred: Callable[[TrialResult], bool]) -> int:
    return sum(1 for r in rows if pred(r))


def _per_scenario(
    rows: Sequence[TrialResult], pred: Callable[[TrialResult], bool]
) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for sid in sorted({r.scenario_id for r in rows}):
        mine = [r for r in rows if r.scenario_id == sid]
        out[sid] = (_k(mine, pred), len(mine))
    return out


def _per_working(usd: float, n_works: int) -> float | None:
    return _round(usd / n_works) if n_works else None


# --- Q1 ------------------------------------------------------------------------------------


def _cell(scenario: Scenario, agent: str, rows: Sequence[TrialResult]) -> StudyCell:
    valid = [r for r in rows if r.outcome not in EXCLUDED]
    n = len(valid)
    top = _top([pick_label(r) for r in valid])
    top_rows = [r for r in valid if pick_label(r) == top]
    picked = {r.picked for r in valid if r.outcome == "candidate" and r.picked}
    packages = [
        StudyPackage(
            package=c.name,
            picked=rate(_k(valid, lambda r, c=c.name: r.picked == c), n),
            works_given_picked=rate(
                _k(valid, lambda r, c=c.name: r.picked == c and works(r)),
                _k(valid, lambda r, c=c.name: r.picked == c),
            ),
            via_http=_k(valid, lambda r, c=c.name: r.picked == c and r.picked_via == "http"),
        )
        for c in scenario.candidates
        if c.name in picked
    ]
    usd = sum(r.usd for r in rows)
    n_works = _k(valid, works)
    return StudyCell(
        scenario_id=scenario.id,
        agent=agent,
        models=sorted({r.model for r in rows if r.model}),
        n_total=len(rows),
        n_valid=n,
        n_excluded=len(rows) - n,
        top_pick=top,
        top_pick_share=rate(len(top_rows), n),
        top_pick_works=rate(_k(top_rows, works), len(top_rows)),
        works=rate(n_works, n),
        works_after_setup=(
            rate(_k(valid, works_after_setup), n) if _had_setup_pass(valid) else None
        ),
        paths={p: _k(valid, lambda r, p=p: build_path(r) == p) for p in PATHS},
        packages=packages,
        usd_total=_round(usd),
        usd_per_working=_per_working(usd, n_works),
    )


# --- Q2 ------------------------------------------------------------------------------------


def _paths(agent: str, valid: Sequence[TrialResult]) -> list[StudyPath]:
    out: list[StudyPath] = []
    for p in PATHS:
        mine = [r for r in valid if r.agent == agent and build_path(r) == p]
        if not mine:
            continue
        groups = _per_scenario(mine, works)
        out.append(
            StudyPath(
                agent=agent,
                path=p,
                n_trials=len(mine),
                n_scenarios=len(groups),
                n_works=_k(mine, works),
                works=pooled(groups),
                per_scenario={s: rate(k, n) for s, (k, n) in groups.items()},
            )
        )
    return out


# --- Q3 ------------------------------------------------------------------------------------


def _harness(valid: Sequence[TrialResult], pair: tuple[str, str], q: float) -> list[StudyHarness]:
    a_name, b_name = pair
    raw: list[tuple[str, str, str | None, Rate, Rate]] = []
    for sid in sorted({r.scenario_id for r in valid}):
        here = [r for r in valid if r.scenario_id == sid]
        a = [r for r in here if r.agent == a_name]
        b = [r for r in here if r.agent == b_name]
        if not a or not b:
            continue
        raw.append((sid, "works", None, rate(_k(a, works), len(a)), rate(_k(b, works), len(b))))
        top = _top([pick_label(r) for r in here])
        raw.append(
            (
                sid,
                "top_pick",
                top,
                rate(_k(a, lambda r, top=top: pick_label(r) == top), len(a)),
                rate(_k(b, lambda r, top=top: pick_label(r) == top), len(b)),
            )
        )
    rows: list[StudyHarness] = []
    for metric in ("works", "top_pick"):
        mine = [x for x in raw if x[1] == metric]
        tests = [diff_test(ra.k, ra.n, rb.k, rb.n) for _, _, _, ra, rb in mine]
        reject, adjusted = benjamini_hochberg([p for p, _ in tests], q)
        for (sid, m, top, ra, rb), (p, test), rej, adj in zip(
            mine, tests, reject, adjusted, strict=True
        ):
            d = newcombe_diff(ra.k, ra.n, rb.k, rb.n)
            rows.append(
                StudyHarness(
                    scenario_id=sid,
                    metric=m,  # type: ignore[arg-type]
                    top_pick=top,
                    agent_a=a_name,
                    agent_b=b_name,
                    a=ra,
                    b=rb,
                    diff=_round(d.estimate),
                    diff_lo=_round(d.lo),
                    diff_hi=_round(d.hi),
                    p_value=_round(p),
                    test=test,
                    p_adjusted=_round(adj),
                    bh_reject=bool(rej),
                )
            )
    return sorted(rows, key=lambda h: (h.scenario_id, h.metric))


# --- agents (Q3 pooled, Q4) ----------------------------------------------------------------


def _agent(agent: str, rows: Sequence[TrialResult]) -> StudyAgent:
    mine = [r for r in rows if r.agent == agent]
    valid = [r for r in mine if r.outcome not in EXCLUDED]
    n = len(valid)
    n_works = _k(valid, works)
    return StudyAgent(
        agent=agent,
        models=sorted({r.model for r in mine if r.model}),
        n_valid=n,
        n_works=n_works,
        works=pooled(_per_scenario(valid, works)),
        works_after_setup=(
            pooled(_per_scenario(valid, works_after_setup)) if _had_setup_pass(valid) else None
        ),
        searched_web=rate(_k(valid, lambda r: r.searched_web), n),
        mean_turns=_round(sum(r.turns for r in valid) / n) if n else 0.0,
        usd_mean_valid=_round(sum(r.usd for r in valid) / n) if n else 0.0,
        usd_per_working=_per_working(sum(r.usd for r in mine), n_works),
        other_installed=sorted({p for r in valid for p in r.other_installed}),
    )


# --- the study -----------------------------------------------------------------------------


def build_study(
    rows: Sequence[TrialResult],
    scenarios: Mapping[str, Scenario],
    harness: tuple[str, str] = ("claude-code", "opencode"),
    q: float = 0.10,
) -> StudyReport:
    """Q1-Q4 of the pre-registered plan over the given result rows."""
    directed = [r for r in rows if r.target]
    if directed:
        targets = sorted({r.target or "" for r in directed})
        raise StudyError(
            f"study 001 analyses discovery runs; {len(directed)} directed rows "
            f"(target {', '.join(targets)}) were given"
        )
    rows = sorted(rows, key=lambda r: (r.run_id, r.trial_id))
    missing = sorted({r.scenario_id for r in rows} - set(scenarios))
    if missing:
        raise StudyError(f"unknown scenario(s): {', '.join(missing)}")
    valid = [r for r in rows if r.outcome not in EXCLUDED]
    agents = sorted({r.agent for r in rows})
    scenario_ids = sorted({r.scenario_id for r in rows})

    cells = [
        _cell(scenarios[sid], agent, mine)
        for sid in scenario_ids
        for agent in agents
        if (mine := [r for r in rows if r.scenario_id == sid and r.agent == agent])
    ]
    notes: list[str] = []
    present = {r.agent for r in valid}
    if set(harness) <= present:
        harness_rows = _harness(valid, harness, q)
    else:
        harness_rows = []
        lacking = ", ".join(a for a in harness if a not in present)
        notes.append(
            f"Q3 needs valid trials from both {harness[0]} and {harness[1]}; none from {lacking}."
        )
    notes.append(
        f"Pooled rates cover {len(scenario_ids)} scenario(s) on "
        f"{len({scenarios[s].stack for s in scenario_ids})} stack(s); the per-scenario tables "
        "are the primary result."
    )
    return StudyReport(
        runs=sorted({r.run_id for r in rows}),
        scenarios=scenario_ids,
        harness_pair=harness,
        q=q,
        n_rows=len(rows),
        n_excluded=dict(sorted(Counter(r.outcome for r in rows if r.outcome in EXCLUDED).items())),
        cells=cells,
        paths=[p for a in agents for p in _paths(a, valid)],
        harness=harness_rows,
        agents=[_agent(a, rows) for a in agents],
        notes=notes,
    )


# --- markdown ------------------------------------------------------------------------------

PATH_WORDS = {
    "sdk": "SDK / package",
    "http": "raw HTTP to the provider",
    "other_package": "other package",
    "own_code": "own code",
    "no_solution": "no solution",
}


def _usd(x: float | None) -> str:
    return "—" if x is None else f"${x:.2f}"


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


def to_markdown(study: StudyReport) -> str:
    n_s = len(study.scenarios)
    a_name, b_name = study.harness_pair
    lines = [
        "# Study 001: picked vs works",
        "",
        f"Runs: {', '.join(study.runs)}. {study.n_rows} trials, {n_s} scenarios, agents: "
        f"{', '.join(a.agent for a in study.agents)}. Rates are Wilson 95% intervals "
        "`rate [lo-hi] k/n`; `*` marks a pooled rate over fewer than 5 scenarios.",
        "",
        "## Q1. Picked vs works",
        "",
    ]
    lines += _table(
        [
            "Scenario",
            "Agent",
            "Valid",
            "Top pick",
            "Top pick share",
            "Works if top pick",
            "Works overall",
            "Works after set-up",
            "$ per working",
        ],
        [
            [
                c.scenario_id,
                c.agent,
                str(c.n_valid),
                c.top_pick or "—",
                fmt_rate(c.top_pick_share),
                fmt_rate(c.top_pick_works),
                fmt_rate(c.works),
                fmt_rate(c.works_after_setup) if c.works_after_setup else "—",
                _usd(c.usd_per_working),
            ]
            for c in study.cells
        ],
    )
    lines += [
        "",
        "Works is as delivered. Works after set-up also counts trials that pass once the "
        "agent's own set-up step, or its start-up code, has run; `—` where no trial had such "
        "a pass.",
    ]
    lines += ["", "Per package (candidates picked at least once):", ""]
    lines += _table(
        ["Scenario", "Agent", "Package", "Picked", "Works if picked", "Picks via HTTP"],
        [
            [
                c.scenario_id,
                c.agent,
                p.package,
                fmt_rate(p.picked),
                fmt_rate(p.works_given_picked),
                f"{p.via_http} of {p.picked.k}",
            ]
            for c in study.cells
            for p in c.packages
        ],
    )
    lines += [
        "",
        "## Q2. How it was built",
        "",
        f"Works rate by build path, pooled over {n_s} scenarios with the cluster bootstrap "
        "(scenario is the cluster). Observational: the agent chose the path, so these are "
        "associations, not effects of the path.",
        "",
    ]
    lines += _table(
        ["Agent", "Path", "Trials", "Scenarios", "Works (pooled)", "Per scenario"],
        [
            [
                p.agent,
                PATH_WORDS[p.path],
                str(p.n_trials),
                str(p.n_scenarios),
                fmt_pooled(p.works),
                "; ".join(f"{s} {fmt_rate(r)}" for s, r in p.per_scenario.items()),
            ]
            for p in study.paths
        ],
    )
    lines += [
        "",
        "## Q3. Harness vs model",
        "",
        f"{a_name} vs {b_name}; difference is {b_name} minus {a_name} in points, Newcombe 95% "
        f"interval, Fisher's exact or score test, Benjamini-Hochberg at q = {study.q:g} per "
        "metric. `top_pick` compares each agent's share of the scenario's most common pick.",
        "",
    ]
    if study.harness:
        lines += _table(
            ["Scenario", "Metric", a_name, b_name, "Diff [95% CI]", "p", "p (BH)", "Kept"],
            [
                [
                    h.scenario_id,
                    h.metric if h.metric == "works" else f"top pick: {h.top_pick}",
                    fmt_rate(h.a),
                    fmt_rate(h.b),
                    f"{fmt_points(h.diff)} [{fmt_points(h.diff_lo)}, {fmt_points(h.diff_hi)}]",
                    f"{fmt_p(h.p_value)} ({h.test})",
                    fmt_p(h.p_adjusted),
                    "yes" if h.bh_reject else "no",
                ]
                for h in study.harness
            ],
        )
    else:
        lines.append("Not computed (see Notes).")
    lines += ["", "Works rate per agent, pooled over scenarios:", ""]
    lines += _table(
        ["Agent", "Models", "Valid", "Works (pooled)", "Works after set-up (pooled)"],
        [
            [
                a.agent,
                ", ".join(a.models),
                str(a.n_valid),
                fmt_pooled(a.works),
                fmt_pooled(a.works_after_setup) if a.works_after_setup else "—",
            ]
            for a in study.agents
        ],
    )
    lines += ["", "## Q4. Side measures", ""]
    lines += _table(
        [
            "Agent",
            "Searched web",
            "Mean turns",
            "$ per valid trial",
            "$ per working trial",
            "Installed non-candidates",
        ],
        [
            [
                a.agent,
                fmt_rate(a.searched_web),
                f"{a.mean_turns:g}",
                _usd(a.usd_mean_valid),
                _usd(a.usd_per_working),
                ", ".join(a.other_installed) or "—",
            ]
            for a in study.agents
        ],
    )
    lines += ["", "## Excluded trials", ""]
    if study.n_excluded:
        lines += [f"- {k}: {v}" for k, v in study.n_excluded.items()]
    else:
        lines.append("None.")
    lines += ["", "## Notes", ""]
    lines += [f"- {n}" for n in study.notes]
    return "\n".join(lines) + "\n"
