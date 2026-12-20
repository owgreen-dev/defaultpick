#!/usr/bin/env bash
# M0 spike: run Claude Code, Codex CLI and OpenCode once each on the hello task,
# through Harbor (local Docker), with every model call going through a local
# LiteLLM proxy on a budget-capped virtual key per agent.
#
# Real vendor keys come from the environment and are handed only to the
# LiteLLM container. They are unset before Harbor starts, so agents only ever
# see a virtual key. Proxy admin and DB passwords are random per run and live
# only in this process. Put the keys in the env without echo or shell history:
#
#   read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY   # paste, Enter
#   read -rs OPENAI_API_KEY && export OPENAI_API_KEY         # paste, Enter
#   infra/harbor/m0_spike.sh [agent ...]
#   unset ANTHROPIC_API_KEY OPENAI_API_KEY
#
# (With a password-manager CLI, e.g. 1Password: op run --env-file=.env.op -- infra/harbor/m0_spike.sh)
#
# Agents default to all three. Outputs go to runs/m0/ (gitignored); copy the
# curated files to traces/golden/ afterwards.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

PER_AGENT_BUDGET_USD="${PER_AGENT_BUDGET_USD:-1.00}"
OUT="$ROOT/runs/m0"
TASK="$ROOT/infra/harbor/tasks/m0-hello"
PROXY_IN_CONTAINER="http://host.docker.internal:4000"

# agent | model (provider/name) | pinned CLI version | base URL | extra harbor args
AGENT_SPECS=(
  "claude-code|anthropic/claude-opus-5-5|2.1.353|$PROXY_IN_CONTAINER|--ak max_turns=15 --ak max_budget_usd=$PER_AGENT_BUDGET_USD"
  "codex|openai/gpt-6.3-astra|0.179.0|$PROXY_IN_CONTAINER/v1|"
  "opencode-v2|anthropic/claude-opus-5-5|2.6.4|$PROXY_IN_CONTAINER/v1|"
)
SELECTED=("$@")

: "${ANTHROPIC_API_KEY:?ANTHROPIC_API_KEY must be set (see the header of this script)}"
: "${OPENAI_API_KEY:?OPENAI_API_KEY must be set (see the header of this script)}"

LITELLM_MASTER_KEY="sk-$(openssl rand -hex 24)"
LITELLM_DB_PASSWORD="$(openssl rand -hex 16)"
export LITELLM_MASTER_KEY LITELLM_DB_PASSWORD
COMPOSE=(docker compose -f "$ROOT/infra/litellm/compose.yaml" -p stackpicks-m0)

# Tear down by project name, without -f: the compose file requires the vendor
# keys, which are unset below, so `down` with the file would fail silently and
# leave a proxy holding real keys running.
cleanup() {
  docker compose -p stackpicks-m0 down -v --remove-orphans >/dev/null 2>&1 || true
  if docker ps --format '{{.Names}}' | grep -q '^stackpicks-m0-'; then
    echo "[m0] WARNING: proxy containers still running; run: docker compose -p stackpicks-m0 down -v" >&2
  fi
}
trap cleanup EXIT

mkdir -p "$OUT/litellm" "$OUT/logs"
echo "[m0] starting LiteLLM proxy"
"${COMPOSE[@]}" up -d --wait >/dev/null

# From here on Harbor must never see real vendor keys.
unset ANTHROPIC_API_KEY OPENAI_API_KEY

admin() { curl -fsS -H "Authorization: Bearer $LITELLM_MASTER_KEY" "$@"; }

for spec in "${AGENT_SPECS[@]}"; do
  IFS='|' read -r agent model version base_url extra <<<"$spec"
  if ((${#SELECTED[@]})) && [[ ! " ${SELECTED[*]} " == *" $agent "* ]]; then continue; fi
  alias="m0-$agent-$(date -u +%Y%m%dT%H%M%SZ)"
  echo "[m0] $agent: minting virtual key $alias (max_budget \$$PER_AGENT_BUDGET_USD)"
  key_json="$(admin -X POST http://127.0.0.1:4000/key/generate -H 'Content-Type: application/json' \
    -d "{\"key_alias\": \"$alias\", \"max_budget\": $PER_AGENT_BUDGET_USD}")"
  SP_VKEY="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["key"])' <<<"$key_json")"
  export SP_VKEY
  unset key_json

  echo "[m0] $agent: harbor run (model $model, version $version)"
  set +e
  # shellcheck disable=SC2086  # $extra is a deliberate word list of flags
  HARBOR_TELEMETRY=off PYTHONWARNINGS=ignore COLUMNS=200 uv run harbor run \
    -p "$TASK" -e docker -n 1 \
    -a "$agent" -m "$model" --ak "version=$version" $extra \
    --base-url "$base_url" --api-key-name SP_VKEY \
    --atif-version 1 --atif-version 2 --atif-allow-major-conversion \
    -o "$OUT/jobs" --job-name "$alias" \
    >"$OUT/logs/$alias.harbor.log" 2>&1
  status=$?
  set -e
  echo "[m0] $agent: harbor exit $status (log: runs/m0/logs/$alias.harbor.log)"

  # Spend as LiteLLM recorded it for this key (key sent as a header, never in a URL).
  curl -fsS -H "Authorization: Bearer $SP_VKEY" http://127.0.0.1:4000/key/info \
    | python3 -c '
import json, sys
info = json.load(sys.stdin).get("info", {})
keep = ("key_alias", "spend", "max_budget", "models", "created_at", "budget_reset_at")
json.dump({k: info.get(k) for k in keep}, sys.stdout, indent=2)
' >"$OUT/litellm/$alias.key_info.json" || true
  unset SP_VKEY

  admin "http://127.0.0.1:4000/spend/logs?start_date=2000-01-01&end_date=2100-01-01" \
    | python3 -c '
import json, sys
alias = sys.argv[1]
rows = json.load(sys.stdin)
keep = ("request_id", "call_type", "model", "model_group", "spend", "prompt_tokens",
        "completion_tokens", "total_tokens", "startTime", "endTime", "metadata")
out = []
for r in rows:
    meta = r.get("metadata") or {}
    if meta.get("user_api_key_alias") != alias:
        continue
    row = {k: r.get(k) for k in keep}
    row["metadata"] = {k: meta.get(k) for k in ("user_api_key_alias", "usage_object", "status")}
    out.append(row)
json.dump(out, sys.stdout, indent=2)
' "$alias" >"$OUT/litellm/$alias.spend_logs.json" || true
done

echo "[m0] done; proxy will be torn down"
