# 0024: study results over MCP, and a registry listing

Status: accepted by OG, 2026-12-30.

## Context
The MCP server could plan, estimate and read runs, which helps people who run DefaultPick.
Most people have a simpler question: which library do agents pick for X, and does it work? The
published study answers it, but the server couldn't.

## Decision
- A fifth tool, `study_results(area, agent)`, reads the published `study.json`. Like the other
  four it is read-only and spends nothing.
- `study.json` ships in the package (72 kB), at the same path as in the repo.
- Every answer carries the caveats and links to the page, report and data, because a client
  may show the numbers without them.
- Counts are added up across tasks only for picks and for picks that worked. Success rates stay
  per task and agent, with intervals; the only pooled rates are the study's own.
- `src/defaultpick/published.py` holds the names and counts for both the results page and the
  tool, so they can't disagree.
- `listed_packages` comes from the current scenario files. If a studied scenario's candidate
  list changes, the study's own list must be saved first.
- `server.json` describes the server for the MCP Registry as `io.github.owgreen-dev/defaultpick`.
  The registry checks ownership through the `mcp-name` comment in the README on PyPI, so the
  PyPI release comes first. OG publishes the listing by hand.

## Consequences
- The answers are as old as the installed version. A new study needs a new release.
- Each release that should appear in the registry needs `server.json` published again;
  `tests/test_registry.py` fails if its version falls behind the package.
