#!/usr/bin/env bash
# StackPicks GitHub Action, main step (action.yml runs this; tests/test_action.py drives it).
#
# Inputs arrive as INPUT_* env vars. Vendor keys (ANTHROPIC_API_KEY, OPENAI_API_KEY) come
# from the job's env and go only to the LiteLLM proxy that `stackpicks run` starts; this
# script never reads or prints them.
#
# Writes: the report to $GITHUB_STEP_SUMMARY, report files to $RUNNER_TEMP/stackpicks-report,
# step outputs to $GITHUB_OUTPUT, and this run's results to
# $RUNNER_TEMP/stackpicks-history/last (cached between runs by action.yml) so the next run
# can compare against it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMP="${RUNNER_TEMP:-/tmp}"
RUNS="$TEMP/stackpicks-runs"
HISTORY="$TEMP/stackpicks-history"
REPORT="$TEMP/stackpicks-report"
SUMMARY="${GITHUB_STEP_SUMMARY:-/dev/null}"
OUTPUT="${GITHUB_OUTPUT:-/dev/null}"

if [ -n "${STACKPICKS_CMD:-}" ]; then
  sp() { "$STACKPICKS_CMD" "$@"; }
else
  sp() { uv run --project "$ROOT" --frozen --quiet stackpicks "$@"; }
fi

die() {
  echo "stackpicks action: $2" >&2
  exit "$1"
}

[ -n "${INPUT_BUDGET_USD:-}" ] || die 2 "budget-usd is required (a hard USD cap for model calls)"

# Scenarios: one per line (or space-separated), relative to the StackPicks repo.
scenarios=()
for s in ${INPUT_SCENARIOS:-}; do
  case "$s" in
    /* | *..*) die 2 "scenario '$s' must be a path inside the StackPicks repo, e.g. scenarios/email/ts-next" ;;
  esac
  [ -f "$ROOT/$s/scenario.yaml" ] || die 2 "no scenario.yaml in $s"
  scenarios+=("$ROOT/$s")
done
[ "${#scenarios[@]}" -gt 0 ] || die 2 "scenarios is empty"

args=(run "${scenarios[@]}"
  --agents "${INPUT_AGENTS:-claude-code}"
  --trials "${INPUT_TRIALS:-5}"
  --budget-usd "$INPUT_BUDGET_USD"
  --concurrency "${INPUT_CONCURRENCY:-1}"
  --runs-dir "$RUNS")
[ -z "${INPUT_PACKAGE:-}" ] || args+=(--package "$INPUT_PACKAGE")
[ -z "${INPUT_MODEL:-}" ] || args+=(--model "$INPUT_MODEL")

mkdir -p "$RUNS" "$REPORT" "$HISTORY"
log="$REPORT/run.log"
sp "${args[@]}" | tee "$log"
run_id="$(sed -n 's/^run_id: \([^ ]*\).*/\1/p' "$log" | tail -n 1)"
[ -n "$run_id" ] || die 1 "stackpicks run printed no run_id"
run_dir="$RUNS/$run_id"

sp report "$run_dir" --format markdown --out "$REPORT/report.md"
sp report "$run_dir" --format json --out "$REPORT/report.json"
sp report "$run_dir" --format html --out "$REPORT/report.html"
sp report "$run_dir" --format benchmark --out "$REPORT/benchmark.json"
cat "$REPORT/report.md" >>"$SUMMARY"

regressions=0
if [ -f "$HISTORY/last/results.jsonl" ]; then
  sp compare "$HISTORY/last" "$run_dir" --min-drop "${INPUT_MIN_DROP:-0.10}" \
    --format markdown --out "$REPORT/compare.md"
  sp compare "$HISTORY/last" "$run_dir" --min-drop "${INPUT_MIN_DROP:-0.10}" \
    --format json --out "$REPORT/compare.json"
  { echo; cat "$REPORT/compare.md"; } >>"$SUMMARY"
  regressions="$(python3 -c 'import json,sys; print(sum(r["regression"] for r in json.load(open(sys.argv[1]))["rows"]))' "$REPORT/compare.json")"
else
  printf '\n_No earlier run in the cache, so nothing to compare against yet._\n' >>"$SUMMARY"
fi

usd="$(python3 -c 'import json,sys; t=sum(json.loads(x)["usd"] for x in open(sys.argv[1]) if x.strip()); print(f"{t:.4f}")' "$run_dir/results.jsonl")"

{
  echo "run-id=$run_id"
  echo "run-dir=$run_dir"
  echo "report-dir=$REPORT"
  echo "usd-spent=$usd"
  echo "regressions=$regressions"
} >>"$OUTPUT"

if [ -n "${INPUT_BADGE_SCENARIO:-}" ] && [ -n "${INPUT_BADGE_PACKAGE:-}" ]; then
  sp report "$run_dir" --format badge --scenario "$INPUT_BADGE_SCENARIO" \
    --package "$INPUT_BADGE_PACKAGE" --out "$REPORT/badge.json"
  python3 - "$REPORT/badge.json" >>"$OUTPUT" <<'PY'
import json, sys
b = json.load(open(sys.argv[1]))
print(f"badge-label={b['label']}")
print(f"badge-message={b['message']}")
print(f"badge-color={b['color']}")
PY
fi

# This run becomes the baseline for the next one.
rm -rf "$HISTORY/last"
mkdir -p "$HISTORY/last"
cp "$run_dir/results.jsonl" "$run_dir/manifest.json" "$HISTORY/last/" 2>/dev/null ||
  cp "$run_dir/results.jsonl" "$HISTORY/last/"

if [ "$regressions" != "0" ] && [ "${INPUT_FAIL_ON_REGRESSION:-false}" = "true" ]; then
  die 1 "$regressions regression(s) against the previous run (see the job summary)"
fi
