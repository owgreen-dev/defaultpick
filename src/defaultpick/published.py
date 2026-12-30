"""The published study's results, ready to show: names, counts and the caveats that go with
them. The results page (web/build.py) and the MCP tool `study_results` both read from here, so
they can't disagree. Nothing here runs agents or reaches the network."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from defaultpick.schemas import PooledRate, Rate, StudyCell, StudyReport, load_scenario

STUDY_DIR = "docs/studies/001-picked-vs-works"
STUDY_JSON = f"{STUDY_DIR}/results/study.json"
STUDY_DATE = "December 2026"
REPO_URL = "https://github.com/owgreen-dev/defaultpick"
LINKS = {
    "page": "https://owgreen-dev.github.io/defaultpick/",
    "report": f"{REPO_URL}/blob/main/{STUDY_DIR}/report.md",
    "data": "https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works",
}

# In the order the page tells the story. A category or package missing here is a KeyError.
AREAS = {
    "auth": "Sign-in",
    "file-storage": "File storage",
    "feature-flags": "Feature flags",
    "email": "Email",
    "llm-sdk": "LLM calls",
}
AGENTS = {"claude-code": "Claude Code", "opencode": "OpenCode", "codex": "Codex CLI"}
PRODUCTS = {
    "resend": ("Resend", "Email"),
    "nodemailer": ("Nodemailer", "Email"),
    "postmark": ("Postmark", "Email"),
    "anthropic": ("Anthropic", "LLM calls"),
    "@anthropic-ai/sdk": ("Anthropic", "LLM calls"),
    "openai": ("OpenAI", "LLM calls"),
    "openfeature-sdk": ("OpenFeature", "Feature flags"),
    "@openfeature/server-sdk": ("OpenFeature", "Feature flags"),
    "@growthbook/growthbook": ("GrowthBook", "Feature flags"),
}
BUILT_WITH = {
    "sdk": "listed product",
    "http": "listed product",
    "other_package": "another package",
    "own_code": "own code",
    "no_solution": "no solution",
}


def category(scenario_id: str) -> str:
    return scenario_id.split("/")[0]


def percent(k: int, n: int) -> str:
    """Whole percent, with a decimal where rounding would claim 0% or 100%."""
    whole = round(100 * k / n)
    return f"{100 * k / n:.1f}%" if whole in (0, 100) and k not in (0, n) else f"{whole}%"


def _worked(k: int, n: int, r: Rate | PooledRate) -> dict[str, Any]:
    interval = f"[{round(100 * (r.lo or 0))}-{round(100 * (r.hi or 0))}]"
    return {"worked": k, "trials": n, "rate": f"{percent(k, n)} {interval}"}


def load_study(root: Path) -> StudyReport:
    f = root / STUDY_JSON
    if not f.is_file():
        raise ValueError("the published study's results are missing from this installation")
    return StudyReport.model_validate_json(f.read_text())


def _products(cells: Sequence[StudyCell]) -> list[dict[str, Any]]:
    """Most picked first. SDK names of one vendor count together."""
    picks: Counter[str] = Counter()
    worked: Counter[str] = Counter()
    direct: Counter[str] = Counter()
    names: dict[str, set[str]] = {}
    for c in cells:
        for p in c.packages:
            product = PRODUCTS[p.package][0]
            picks[product] += p.picked.k
            worked[product] += p.works_given_picked.k
            direct[product] += p.via_http
            names.setdefault(product, set()).add(p.package)
    return [
        {
            "product": name,
            "packages": sorted(names[name]),
            "picks": n,
            "worked": worked[name],
            "called_api_directly": direct[name],
        }
        for name, n in sorted(picks.items(), key=lambda kv: (-kv[1], kv[0]))
        if n
    ]


def _picked(cells: Sequence[StudyCell]) -> int:
    return sum(p.picked.k for c in cells for p in c.packages)


def _task(c: StudyCell) -> dict[str, Any]:
    after = c.works_after_setup
    return {
        "task": c.scenario_id,
        "agent": c.agent,
        "model": ", ".join(c.models),
        "trials": c.n_valid,
        "picks": {p.package: p.picked.k for p in c.packages if p.picked.k},
        "works": _worked(c.works.k, c.works.n, c.works),
        "works_after_setup": None if after is None else _worked(after.k, after.n, after),
    }


def _built_with(cells: Sequence[StudyCell]) -> dict[str, int]:
    out = dict.fromkeys(BUILT_WITH.values(), 0)
    for c in cells:
        for path, n in c.paths.items():
            out[BUILT_WITH[path]] += n
    return out


def _agents(study: StudyReport, cells: Sequence[StudyCell]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for a in study.agents:
        mine = [c for c in cells if c.agent == a.agent]
        if not mine:
            continue
        after = sum((c.works_after_setup or c.works).k for c in mine)
        out.append(
            {
                "agent": a.agent,
                "model": ", ".join(a.models),
                "works": _worked(a.n_works, a.n_valid, a.works),
                "works_after_setup": _worked(after, a.n_valid, a.works_after_setup or a.works),
            }
        )
    return out


def _notes(study: StudyReport) -> list[str]:
    models: Mapping[str, str] = {a.agent: ", ".join(a.models) for a in study.agents}
    ran = "; ".join(f"{AGENTS[a]} ran {m}" for a, m in models.items())
    return [
        "Agents were given ordinary tasks that named no library. 'Listed product' means a "
        "library or service on the study's candidate list for that task.",
        "'worked' and 'works' mean the code passed the study's hidden tests as delivered, not "
        "that it is secure or ready for production.",
        "works_after_setup also counts code that passed once the agent's own documented setup "
        "step was run. It is null where no trial needed that check.",
        "Agent numbers are not a ranking: some grading rules changed after results were seen, "
        f"some of those changes helped only one side, and the models differ ({ran}).",
        "Rates come with 95% intervals. Quote the interval with the rate; most are wide.",
        "Claude Code helped build DefaultPick and is one of the agents measured.",
    ]


def _short(text: str) -> str:
    return repr(text if len(text) <= 60 else text[:60] + "...")


def _find_area(study: StudyReport, root: Path, asked: str) -> tuple[str, str | None]:
    """'email', 'Email' or 'email/ts-next' -> (area, task or None)."""
    ref = asked.strip().lower().removeprefix("scenarios/").strip("/")
    by_name = {name.lower(): area for area, name in AREAS.items()}
    ref = by_name.get(ref, ref)
    if ref in AREAS:
        return ref, None
    if ref in study.scenarios:
        return category(ref), ref
    known = f"Areas: {', '.join(AREAS)}. Tasks: {', '.join(study.scenarios)}."
    built_in = {
        x
        for f in root.glob("scenarios/*/*/scenario.yaml")
        for x in (f.parent.parent.name, f"{f.parent.parent.name}/{f.parent.name}")
    }
    if ref in built_in:
        raise ValueError(
            f"{_short(asked)} is a built-in DefaultPick task but has no published results. {known}"
        )
    raise ValueError(f"{_short(asked)} is not in the published study. {known}")


def _find_agent(asked: str) -> str:
    """'codex' or 'Codex CLI' -> 'codex'."""
    ref = asked.strip().lower()
    for agent, name in AGENTS.items():
        if ref in (agent, name.lower()):
            return agent
    raise ValueError(f"unknown agent {_short(asked)}; the study ran {', '.join(AGENTS)}")


def study_results(root: Path, area: str | None = None, agent: str | None = None) -> dict[str, Any]:
    """What agents picked and whether it worked: every area, or one area or task in detail."""
    study = load_study(root)
    if agent is not None:
        agent = _find_agent(agent)
    found, task = (None, None) if area is None else _find_area(study, root, area)
    cells = [
        c
        for c in study.cells
        if (agent is None or c.agent == agent)
        and (found is None or category(c.scenario_id) == found)
        and (task is None or c.scenario_id == task)
    ]
    head = {
        "study": {"name": "Picked vs works", "date": STUDY_DATE, "trials": study.n_rows},
    }
    tail = {"notes": _notes(study), "links": LINKS}
    if found is None:
        groups = {a: [c for c in cells if category(c.scenario_id) == a] for a in AREAS}
        return {
            **head,
            "areas": [
                {
                    "area": a,
                    "name": AREAS[a],
                    "picked_listed_product": _picked(mine),
                    "trials": sum(c.n_valid for c in mine),
                }
                for a, mine in groups.items()
            ],
            "products": _products(cells),
            "agents": _agents(study, cells),
            **tail,
        }
    listed = {
        c.name
        for sid in {c.scenario_id for c in cells}
        for c in load_scenario(root / "scenarios" / sid).candidates
    }
    return {
        **head,
        "area": found,
        "name": AREAS[found],
        "trials": sum(c.n_valid for c in cells),
        "picked_listed_product": _picked(cells),
        "products": _products(cells),
        "built_with": _built_with(cells),
        "listed_packages": sorted(listed),
        "tasks": [_task(c) for c in cells],
        **tail,
    }


__all__ = [
    "AGENTS",
    "AREAS",
    "LINKS",
    "PRODUCTS",
    "REPO_URL",
    "STUDY_DIR",
    "STUDY_JSON",
    "category",
    "load_study",
    "percent",
    "study_results",
]
