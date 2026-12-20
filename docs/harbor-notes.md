# Harbor notes (M0, 2026-12-20)

How StackPicks drives Claude Code, Codex CLI and OpenCode through Harbor. Everything
here was checked against Harbor 0.30.0's `--help`, its installed source and
docs.harborframework.com on 2026-12-20, then run live. Per CLAUDE.md, agent and Harbor
flags come from this file or `--help`, never from memory.

## Versions used

| Component | Version | Pinned how |
|---|---|---|
| Harbor | 0.30.0 (latest stable; newer uploads are nightly `.dev` builds) | `harbor==0.30.0` in pyproject / uv.lock |
| LiteLLM (proxy image and Python lib) | 1.112.2 (2026-12-04) | `ghcr.io/berriai/litellm:v1.112.2@sha256:3c60…ed6f`; `litellm==1.112.2` |
| Postgres for LiteLLM keys | 17.12 | `postgres:17-alpine@sha256:8496…c325` |
| Claude Code | 2.1.353 | `--ak version=2.1.353` |
| Codex CLI | 0.179.0 | `--ak version=0.179.0` |
| OpenCode (v2, npm `@opencode/cli`) | 2.6.4 | `--ak version=2.6.4` on agent `opencode-v2` |

LiteLLM is pinned two weeks back on purpose: it holds the real vendor keys, and it ships
several releases a day. The three agent CLIs also release almost daily.

## The run, end to end

```
host: op/bws run → infra/harbor/m0_spike.sh
  ├─ docker compose up: LiteLLM proxy (real vendor keys) + throwaway Postgres
  ├─ POST /key/generate → one virtual key per agent, max_budget $1.00
  ├─ unset real vendor keys
  └─ harbor run (per agent) ──► agent container (pinned CLI) ──► host.docker.internal:4000 ──► vendor
                              └─ separate verifier container (tests baked in, no network)
```

Command used for the live run (Bitwarden Secrets Manager; secret names become env var names):

```bash
BWS_ACCESS_TOKEN="$(security find-generic-password -s bws-stackpicks -w)" \
  bws run --project-id <stackpicks project id> -- infra/harbor/m0_spike.sh
```

The script runs this once per agent ([infra/harbor/m0_spike.sh](../infra/harbor/m0_spike.sh)):

```bash
HARBOR_TELEMETRY=off uv run harbor run \
  -p infra/harbor/tasks/m0-hello -e docker -n 1 \
  -a <agent> -m <provider/model> --ak version=<cli version> [agent kwargs] \
  --base-url <proxy URL> --api-key-name SP_VKEY \
  --atif-version 1 --atif-version 2 --atif-allow-major-conversion \
  -o runs/m0/jobs --job-name <alias>
```

| Agent (`-a`) | `-m` | `--base-url` | Extra kwargs |
|---|---|---|---|
| `claude-code` | `anthropic/claude-opus-5-5` | `http://host.docker.internal:4000` | `--ak max_turns=15 --ak max_budget_usd=1.00` |
| `codex` | `openai/gpt-6.3-astra` | `http://host.docker.internal:4000/v1` | none |
| `opencode-v2` | `anthropic/claude-opus-5-5` | `http://host.docker.internal:4000/v1` | none |

`--api-key-name SP_VKEY` makes Harbor read the virtual key from `$SP_VKEY` on the host and
inject it as `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` in the container. Harbor also falls back
to *ambient* `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`, so the real keys must be unset before
`harbor run`. `harbor run ... --dry-run` prints the resolved model, endpoint and key source
without running anything; use it to check wiring for free.

## What Harbor actually runs inside the container

From the trial logs (`runs/<job>/<trial>/trial.log`):

```bash
# Claude Code
claude --verbose --output-format=stream-json --max-turns 15 --max-budget-usd 1.0 \
  --disallowedTools WebSearch,WebFetch --permission-mode=bypassPermissions --print \
  < instruction.txt | tee /logs/agent/claude-code.txt

# Codex CLI
codex exec --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check \
  --model gpt-6.3-astra --json --enable unified_exec -c web_search=disabled -- - \
  < instruction.txt | tee /logs/agent/codex.txt

# OpenCode v2
opencode run --standalone --model=anthropic/claude-opus-5-5 --format=json --thinking --auto \
  < instruction.txt | tee /logs/agent/opencode-v2.txt
```

| Need (from SPEC M0) | Claude Code | Codex CLI | OpenCode v2 |
|---|---|---|---|
| Non-interactive prompt | `--print`, prompt on stdin | `exec -- -`, prompt on stdin | `run`, prompt on stdin |
| Structured output | `--output-format=stream-json` | `--json` (JSONL events) | `--format=json` (JSONL events) |
| Permission bypass | `--permission-mode=bypassPermissions` (Harbor default) | `--dangerously-bypass-approvals-and-sandbox` | `--auto` |
| Turn limit | `--ak max_turns=N` → `--max-turns` | none exposed by Harbor | none exposed by Harbor |
| Spend limit in the CLI | `--ak max_budget_usd=X` → `--max-budget-usd` | none | none |
| Time limit | task `[agent] timeout_sec` (all agents) | same | same |
| API-key auth | `ANTHROPIC_API_KEY` (+ `ANTHROPIC_BASE_URL`) | `OPENAI_API_KEY` (+ `OPENAI_BASE_URL`) | per model slug; Anthropic provider here |
| Version command | `claude --version` | `codex --version` | `opencode --version` (private install under `~/.harbor/agents/opencode-v2`) |
| Version pin | `--ak version=…` (installs that version unless the image already has it) | same | same |

For Codex and OpenCode, the LiteLLM key budget and the task timeout are the only spend
and turn limits. `harbor agent schema <agent>` lists every kwarg; `harbor agent auth <agent>`
shows key and base-URL resolution.

## Task layout

`harbor task init` scaffolds this; our M0 task is
[infra/harbor/tasks/m0-hello/](../infra/harbor/tasks/m0-hello/):

```
m0-hello/
├── instruction.md          # the prompt the agent receives
├── task.toml               # schema_version 1.4
├── environment/Dockerfile  # agent sandbox (built from this dir only)
└── tests/
    ├── Dockerfile          # separate verifier image; tests are COPY'd in here
    ├── test.sh             # writes /logs/verifier/reward.txt (or reward.json)
    └── test_outputs.py
```

The parts of `task.toml` that matter to StackPicks:

```toml
artifacts = [{ source = "/app", destination = "workspace" }]  # workspace snapshot → verifier + host

[verifier]
environment_mode = "separate"   # fresh container; agent's filesystem is NOT inherited
network_mode = "no-network"

[agent]
timeout_sec = 300.0
network_mode = "allowlist"      # only during agent.run(); install uses [environment]
allowed_hosts = []              # Harbor auto-allowlists the --base-url host

[environment]
network_mode = "public"
cpus = 2
memory_mb = 2048
```

How hidden tests stay hidden: the agent image is built from `environment/` only, and
`tests/` is baked into a different image (`tests/Dockerfile`) used only by the separate
verifier after the agent exits. The verifier receives the agent's output only through
declared `artifacts`. Harbor sanitizes these (setuid bits cleared; symlinks pointing
outside the artifact are skipped). The agent container never holds `tests/`; the
verifier runs only after the agent exits. Live check: the canary string in
`test_outputs.py` appears in none of the three trajectories, native logs or workspace
snapshots, and no agent referenced `/tests`.

Not yet set and needed by StackPicks: `[agent] user = "<non-root>"`. With the stock
`ubuntu:24.04` image the agents ran as root.

## Output layout (one trial)

```
runs/m0/jobs/<job>/<task>__<id>/
├── result.json, config.json, trial.log, lock.json
├── agent/
│   ├── trajectory.json            # ATIF-v1.7 (all three agents)
│   ├── trajectory.atif.jsonl      # ATIF-v2.0: native for claude-code and codex, converted for opencode-v2
│   ├── trajectory.atif-e.jsonl    # ATIF-v2 events: claude-code and codex only
│   ├── <agent>.txt                # raw CLI stdout (stream-json / JSONL)
│   └── sessions/ …                # native session files (Claude .jsonl, Codex rollout)
├── verifier/ reward.txt, test-stdout.txt
└── artifacts/ workspace/ …, manifest.json
```

Curated copies of the three live trials are in [traces/golden/m0/](../traces/golden/m0/).
Local paths in `result.json`/`config.json` are rewritten to `<repo>`, and OpenCode's SQLite
store is left out.

## Sample output

Claude Code, last stream-json event:
```json
{"type": "result", "subtype": "success", "is_error": false, "num_turns": 2, "duration_ms": 2920,
 "total_cost_usd": 0.0943856, "terminal_reason": "completed",
 "result": "I created `/app/hello.txt`. It holds the single line `Hello, world!` and ends with a newline."}
```

Codex, final events:
```json
{"type":"item.completed","item":{"id":"item_3","type":"agent_message","text":"Created and verified `hello.txt` containing exactly `Hello, world!` on one line.","phase":"final_answer"}}
{"type":"turn.completed","usage":{"input_tokens":17113,"cached_input_tokens":8492,"cache_write_input_tokens":8615,"output_tokens":89,"reasoning_output_tokens":0}}
```

OpenCode v2, last event (truncated):
```json
{"type":"step_finish","sessionID":"ses_d6b2…","part":{"type":"step-finish","reason":"stop","cost":0.0030088,"toke…
```

Verifier (all three):
```
PASSED ../tests/test_outputs.py::test_hello_txt
1 passed in 0.01s
```

## Cost and time per trial (live, 2026-12-20)

| Agent | Model | Reward | Steps | Prompt tok (cache read / write) | Output tok | Cost (LiteLLM key spend) | Install | Agent run | Trial total |
|---|---|---|---|---|---|---|---|---|---|
| Claude Code 2.1.353 | claude-opus-5-5 | 1.0 | 3 | 35,248 (17,548 / 17,696) | 119 | **$0.0944** | 67 s | 6 s | 130 s |
| Codex 0.179.0 | gpt-6.3-astra | 1.0 | 8 | 17,113 (8,492 / 8,615) | 89 | **$0.0932** | 65 s | 8 s | 125 s |
| OpenCode 2.6.4 | claude-opus-5-5 | 1.0 | 3 | 9,160 (9,154 / 9,252) | 113 | **$0.0504** | 152 s | 7 s | 229 s |
| **Total** | | | | | | **$0.238** | | | |

- Cost is almost all first-turn **cache writes** of each agent's system prompt and tool
  definitions (about 17.5K tokens for Claude Code, 8.5K for Codex, 9K for OpenCode).
  Thinking and reasoning tokens were 0 on this task. ATIF `total_prompt_tokens` /
  `total_completion_tokens` leave cache writes out (they sit in `extra`), so cost must
  come from `cost_usd`, never be recomputed from those two totals.
- Harbor's per-trial `cost_usd` matched the LiteLLM key spend to the cent for all three.
  Sources differ: Claude Code reports its own estimate; Harbor computes Codex and
  OpenCode costs with LiteLLM's pricing, which downloads the price map from GitHub
  `main` at import time. **Use LiteLLM key spend as the source of truth.**
- Installing the CLI takes most of each trial (65–152 s, from the internet on every
  trial). Pre-installing the pinned CLIs in the sandbox images should cut a trial to
  about 1 minute. Harbor reuses an installed CLI when its version matches the pin.
- The zero-cost smoke test (real proxy, fake vendor keys) is a cheap way to check
  wiring: the 401 comes back from the vendor through the proxy and nothing is billed.

## Gotchas found in M0

1. **Restricted network turns web search off.** With `[agent] network_mode = "allowlist"`
   or `"no-network"`, Harbor automatically sets `disable_web_search=True`. That's why
   Claude Code got `--disallowedTools WebSearch,WebFetch` and Codex got
   `-c web_search=disabled`. Per Harbor's docs, setting `--ak disable_web_search=false`
   explicitly overrides this. Provider-hosted search then runs outside the sandbox, while
   client-side fetches stay blocked by the allowlist. Not yet tested live; M1 must test it
   for `web: on` scenarios.
2. **Harbor telemetry is on by default.** It sends agents, models, tokens, cost and job
   IDs to PostHog. Always set `HARBOR_TELEMETRY=off`. LiteLLM proxy telemetry is off unless
   consented; the compose file also sets `LITELLM_TELEMETRY_DISABLED=true`.
3. **New models outrun LiteLLM's price table.** `gpt-6.3-astra` (Codex's top model) is
   only priced on LiteLLM `main`. Without a price, LiteLLM records $0 spend and
   `max_budget` never trips. Every model in `infra/litellm/config.yaml` needs an
   explicit price (`model_info.*_cost_per_token`) unless the pinned table has it.
4. **Compose down needs the same variables as up.** The compose file requires the vendor
   keys, so `docker compose -f … down` fails after they're unset. The first smoke run
   left a proxy running. Tear down by project name instead: `docker compose -p <name> down -v`.
5. **Codex trajectories include long system and developer steps.** The v1 trajectory has
   4 `source: system` steps plus an `<environment_context>` user step before the prompt.
   Mention detection must read `source: agent` steps only, as the spec intends.
6. **LiteLLM `/spend/logs` filtering failed.** My filter on
   `metadata.user_api_key_alias` returned no rows, and the per-key totals from
   `/key/info` were fine. M1 should save the raw `/spend/logs` response before filtering
   (or query by key hash) to get per-request rows.
7. **zsh doesn't word-split.** Ad hoc loops over `"$spec"` need bash. The script is bash.
