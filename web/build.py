"""Build the public results page from a study's saved results.

    uv run python web/build.py --out dist/web

One self-contained HTML file: no trackers, no outside scripts, fonts or images. Numbers come
from study.json; the few written by hand are checked against the report in tests/test_web.py.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import TypedDict

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from defaultpick.schemas import PooledRate, Rate, StudyReport

HERE = Path(__file__).resolve().parent
STUDY_JSON = HERE.parent / "docs/studies/001-picked-vs-works/results/study.json"

# In the order the page tells the story. A category or package missing here is a KeyError.
AREAS = {
    "auth": "Sign-in",
    "file-storage": "File storage",
    "feature-flags": "Feature flags",
    "email": "Email",
    "llm-sdk": "LLM calls",
}
STACKS = {
    "ts-next": "Next.js",
    "ts-node-api": "Node API",
    "py-fastapi": "Python FastAPI",
    "go-chi": "Go",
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


class Area(TypedDict):
    name: str
    picked: int
    trials: int


class Product(TypedDict):
    name: str
    area: str
    picks: int


class TaskCell(TypedDict):
    agent: str
    works: int
    after: int
    trials: int
    interval: str


class Task(TypedDict):
    id: str
    name: str
    cells: list[TaskCell]


def _category(scenario_id: str) -> str:
    return scenario_id.split("/")[0]


def areas(study: StudyReport) -> list[Area]:
    """How often a build used a library or service from the candidate list, by area."""
    picked: Counter[str] = Counter()
    trials: Counter[str] = Counter()
    for c in study.cells:
        name = AREAS[_category(c.scenario_id)]
        picked[name] += sum(p.picked.k for p in c.packages)
        trials[name] += c.n_valid
    return [
        {"name": n, "picked": picked[n], "trials": trials[n]} for n in AREAS.values() if trials[n]
    ]


def products(study: StudyReport) -> list[Product]:
    """Picks per product, most picked first. SDK names of one vendor count together."""
    picks: Counter[tuple[str, str]] = Counter()
    for c in study.cells:
        for p in c.packages:
            picks[PRODUCTS[p.package]] += p.picked.k
    ranked = sorted(picks.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"name": name, "area": area, "picks": n} for (name, area), n in ranked]


def _percent(k: int, n: int) -> str:
    """Whole percent, with a decimal where rounding would claim 0% or 100%."""
    whole = round(100 * k / n)
    return f"{100 * k / n:.1f}%" if whole in (0, 100) and k not in (0, n) else f"{whole}%"


def _interval(r: Rate | PooledRate) -> str:
    return f"{round(100 * (r.lo or 0))}–{round(100 * (r.hi or 0))}"  # noqa: RUF001


def tasks(study: StudyReport) -> list[Task]:
    by = {(c.scenario_id, c.agent): c for c in study.cells}
    cats, stacks = list(AREAS), list(STACKS)

    def order(sid: str) -> tuple[int, int]:
        cat, stack = sid.split("/")
        if cat not in AREAS or stack not in STACKS:
            raise KeyError(f"no display name for task {sid}")
        return cats.index(cat), stacks.index(stack)

    out: list[Task] = []
    for sid in sorted({c.scenario_id for c in study.cells}, key=order):
        cat, stack = sid.split("/")
        cells: list[TaskCell] = []
        for agent, label in AGENTS.items():
            c = by[sid, agent]
            after = c.works_after_setup or c.works
            cells.append(
                {
                    "agent": label,
                    "works": c.works.k,
                    "after": after.k,
                    "trials": c.n_valid,
                    "interval": _interval(c.works),
                }
            )
        out.append({"id": sid, "name": f"{AREAS[cat]}, {STACKS[stack]}", "cells": cells})
    return out


def _agents(study: StudyReport) -> list[dict[str, object]]:
    rows = tasks(study)
    out: list[dict[str, object]] = []
    for i, (agent, label) in enumerate(AGENTS.items()):
        a = next(x for x in study.agents if x.agent == agent)
        after = sum(r["cells"][i]["after"] for r in rows)
        out.append(
            {
                "name": label,
                "model": ", ".join(a.models),
                "works": _percent(a.n_works, a.n_valid),
                "works_ci": _interval(a.works),
                "after": _percent(after, a.n_valid),
                "after_ci": _interval(a.works_after_setup or a.works),
            }
        )
    return out


def render(study: StudyReport) -> str:
    rows = tasks(study)
    auth = [c for r in rows if r["id"].startswith("auth/") for c in r["cells"]]
    env = Environment(
        loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
        trim_blocks=True, lstrip_blocks=True,
    )  # fmt: skip
    products_ = products(study)
    return env.get_template("index.html.j2").render(
        n_trials=study.n_rows,
        n_tasks=len(rows),
        areas=areas(study),
        products=products_,
        most_picks=products_[0]["picks"],
        tasks=rows,
        agent_names=list(AGENTS.values()),
        agents=_agents(study),
        auth_trials=sum(c["trials"] for c in auth),
        auth_failed=sum(c["trials"] - c["works"] for c in auth),
        auth_fixed=sum(c["after"] - c["works"] for c in auth),
        repo="https://github.com/owgreen-dev/defaultpick",
        study_path="docs/studies/001-picked-vs-works",
        dataset="https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works",
    )


def main(out: Path) -> Path:
    study = StudyReport.model_validate_json(STUDY_JSON.read_text())
    html = render(study)
    out.mkdir(parents=True, exist_ok=True)
    page = out / "index.html"
    page.write_text(html)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the public results page.")
    parser.add_argument("--out", type=Path, default=Path("dist/web"))
    print(main(parser.parse_args().out))
