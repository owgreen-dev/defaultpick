# 0019: Study report schema and `stackpicks study`

Date: 2026-12-26 (M9). Status: accepted.

## Context

M9's first public study is
[docs/studies/001-picked-vs-works](../studies/001-picked-vs-works/plan.md). It asks whether
agent-chosen integrations work, how that depends on the build path, and whether the
harness changes it with the model held fixed. The M6 report is per run and per cell. The
study needs tables across runs (Claude Code + OpenCode in one run, Codex in another),
build paths pooled over scenarios, and a harness contrast. Nothing in the report or compare
models covers that, so the study gets its own output model.

## Decision

**Schema** (`stackpicks.schemas`, `STUDY_SCHEMA_VERSION = 1`, new):
- `StudyReport` holds runs, scenarios, harness pair, q, row and exclusion counts, and the
  `cells`, `paths`, `harness`, `agents` and `notes` sections.
- `StudyCell` (Q1, scenario × agent):
  - top pick and its share;
  - works rate for the top pick, and overall;
  - valid trials per build path;
  - per-package picked, works-if-picked and via-HTTP counts;
  - $ per working trial.
- `StudyPath` (Q2, agent × build path): works rate pooled over scenarios, with each
  scenario's rate.
- `StudyHarness` (Q3, scenario × metric): `works` or `top_pick`, with a Newcombe interval
  for b − a, the test used, the p value, the BH-adjusted p value and whether BH keeps it.
- `StudyAgent` (Q3 pooled, Q4): pooled works rate, web-search rate, mean turns, $ per
  valid trial, $ per working trial, and installed non-candidates.
- `BuildPath` is `sdk | http | other_package | own_code | no_solution`.

**Definitions** (`stackpicks.study`, matching the pre-registered plan):
- Build path comes from outcome and `picked_via`.
- A trial *works* when its tests pass. A candidate pick also needs `used_by_check`, the
  same rule as the report's `correct`. `no_solution` never works.
- The pick label is the candidate, or the build path when no candidate was picked. The top
  pick is the most common label (ties alphabetical). For Q3 it is taken over all agents'
  valid trials in the scenario.
- Excluded trials (infra error, skipped, budget-cut) are counted but not analysed, as in
  the report.

**Statistics:** nothing new.
- Wilson via `report.model.rate`.
- Pooled rates via `report.model.pooled`, the M3 cluster bootstrap. The clusters are
  scenarios instead of prompts, so `n_prompts` in a pooled rate counts scenarios, and
  fewer than 5 marks it unreliable.
- `stats.newcombe_diff` and `stats.diff_test` (Fisher's exact or score test).
- `stats.benjamini_hochberg` per metric.

**CLI:** `stackpicks study RUN... --out DIR [--harness a,b] [--q 0.10]` writes `study.md`
and `study.json`.
- It refuses directed rows, a run given twice, a run with no trials, a corrupt results
  line (naming the file and line), unknown scenarios, and an `--out` that is a file. Each
  exits 1 with a message.

## Consequences

- The coverage grid in decision 0007 tested the bootstrap with prompts as clusters, 5–10
  clusters. Scenario clusters are fewer (12 at most in Study 001) and differ more. So
  pooled intervals are a summary, and the per-scenario Wilson tables are the primary
  result. The study report says so in its notes.
- Codex is reported next to the harness pair but not tested against it, because it runs a
  different model.
- Charts for the write-up are drawn from `study.json`. They are not part of this schema.
