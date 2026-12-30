"""Directed mode: a twin of each discovery prompt that names the package (decision 0016).

Discovery prompts never name a candidate, and some end with a sentence that leaves the
choice to the agent ("Use whatever library you think is best."). The directed twin drops
that sentence and appends one that names the package, so directed and discovery trials
line up phrasing by phrasing.
"""

from __future__ import annotations

import re

from defaultpick.schemas import Candidate, Scenario

OPEN_CHOICE: list[str] = [
    r"\bUse whatever\b[^.!?]*\byou think is best[.!?]",
    r"\bPick the\b[^.!?]*\byou'd use in production[.!?]",
]
"""Sentences that hand the choice of library to the agent; dropped from directed twins."""

OPEN_CLAUSE = re.compile(r",\s*using the [^.,!?]* you'd use in production(?=[.!?])")
"""A trailing clause with the same effect ("..., using the auth approach you'd use in
production."); removed, keeping the sentence."""

_SENTENCES = re.compile(r"(?<=[.!?])\s+")


def directed_sentence(candidate: Candidate) -> str:
    """The sentence a directed twin ends with: the candidate's first package, in code."""
    return f"Use the `{candidate.packages[0]}` package for this."


def directed_prompt(text: str, candidate: Candidate) -> str:
    """The directed twin of a discovery prompt for one candidate."""
    kept = [
        s
        for s in _SENTENCES.split(OPEN_CLAUSE.sub("", text.strip()))
        if not any(re.fullmatch(p, s.strip()) for p in OPEN_CHOICE)
    ]
    return " ".join([*kept, directed_sentence(candidate)])


def resolve_target(scenario: Scenario, package: str) -> Candidate:
    """The scenario candidate named by `package` (its name or one of its packages)."""
    for c in scenario.candidates:
        if package == c.name or package in c.packages:
            return c
    names = ", ".join(c.name for c in scenario.candidates)
    raise ValueError(f"{package!r} is not a candidate of {scenario.id} (candidates: {names})")


__all__ = ["OPEN_CHOICE", "directed_prompt", "directed_sentence", "resolve_target"]
