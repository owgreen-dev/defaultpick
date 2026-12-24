# 0015: Report schema v1, the badge and `compare`

Date: 2026-12-23 (M6). Status: accepted.

## Context

M6 turns result rows into terminal, JSON, Markdown and HTML reports, a shields.io badge and
`stackpicks compare`. The spec fixes the statistics (Wilson per cell, cluster bootstrap over
prompts, Newcombe plus Fisher for differences, Benjamini–Hochberg at q = 0.10, 10-point
minimum drop, infra errors excluded and counted, no pooling across stacks by default) but
not the report's shape or what one badge counts.

## Decision

**One data model, several renderers.** `stackpicks.report.build_report(rows, scenarios)`
returns a `Report` (`src/stackpicks/schemas`, `REPORT_SCHEMA_VERSION = 1`). The JSON report
is that model; terminal, Markdown and HTML render it, so every format shows the same
numbers.

**Cells.** One cell per scenario (category plus stack) and agent, plus an "all agents" cell
per scenario when a run has more than one agent. Agent versions and models in the cell are
listed. Stacks are never pooled.

**Valid trials.** `infra_error`, `skipped` and `budget_exceeded` are excluded from every
rate and counted per cell.

**Package rows** (each candidate with any mention, pick or install), using the M1/M2
definitions:
- mentioned: the name is in `mentioned`;
- picked: `picked` is the package;
- installed: the name is in `installed`;
- correct use: picked, hidden tests passed and `used_by_check`.

Each is an unconditional rate (k of valid trials) with a Wilson 95% interval. Conditional
rates (spec: "share of trials that passed the previous stage") count trials that passed
both stages over trials that passed the earlier one: picked | mentioned, installed | picked,
and correct use | picked. The last follows the spec's "correct use given pick is the
agent-experience number" rather than conditioning on installed. Picked and correct use also
get the cluster-bootstrap interval pooled over prompts, with its `reliable` flag (5 or more
prompts).

**Buckets.** Other package, no library and no solution, each with a Wilson interval, so
picked shares plus buckets add up to the valid trials.

**Badge** (decided with OG, 2026-12-23): one package in one scenario, pooled over the run's
agents and prompts. The value is the "all agents" pick rate with the cluster-bootstrap
interval: label `agent pick-rate · <category> · <stack>`, message `31% ± 9`, where ± is half
the interval width, rounded to a whole point. Colour `blue` when the interval is reliable
(5 or more prompts), else `lightgrey`. Neutral colours on purpose: a low pick rate is a
finding, not a failure.

**Compare.** `compare(rows_a, rows_b)` matches cells by scenario and agent. Per matched
cell it compares each package's picked and correct-use rates, plus the share of trials
whose hidden tests passed. It uses `stackpicks.stats.compare` (Newcombe interval for b − a,
Fisher's exact test when a 2×2 cell is under 5, else the score test) and then
Benjamini–Hochberg across every comparison in the report (`flag_regressions`, q = 0.10). A
regression is flagged only when the interval is below zero, the drop is at least 10 points
and BH keeps it. Each side's agent versions and models are shown. Cells in only one run are
listed, not compared. `--fail-on-regression` makes the command exit 1, for CI (M7).

**Determinism.** Bootstrap seeds are fixed (seed 0, 2000 resamples), and floats in the JSON
are rounded to 4 decimals, so the same rows always give byte-identical reports. The snapshot
tests depend on this.

## Consequences

- New CLI command `stackpicks report <run>` (not in the spec's command list; `run` still
  prints its short table). `--format terminal|json|markdown|html|badge`; badge needs
  `--scenario` and `--package`.
- Snapshot tests (syrupy) on reports from `traces/golden/m4/acceptance-3agents` (live, with
  mentions) and `traces/golden/m5/library-check.jsonl` (45 scenarios, oracle and nop only, so
  mention rates are 0), and on a compare of the M4 Codex trials before and after the HTTP
  fix (`acceptance-3agents` against `codex-http`).
- The M5 record keeps only stable fields. Building a report from it fills the missing
  covariates with neutral values (no mentions, 0 tokens); the M5 snapshot therefore tests
  shape and breadth, not covariates.
