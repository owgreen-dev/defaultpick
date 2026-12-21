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

---

# M1 additions (2026-12-20)

## How `stackpicks run` drives Harbor

Each run compiles one Harbor task per trial (`runs/<run_id>/tasks/<trial_id>/`) and runs
one Harbor job per trial attempt, one trial at a time:

```bash
harbor run -p runs/<run_id>/tasks/<trial_id> -e docker -n 1 -a claude-code \
  -o runs/<run_id>/jobs --job-name <trial_id>-a<attempt> -y \
  -m anthropic/claude-opus-5-5 --ak version=2.1.353 \
  --ak max_turns=40 --ak max_budget_usd=<min(scenario max_usd, budget left)> \
  --ak disable_web_search=false \
  --base-url http://host.docker.internal:4000 --api-key-name SP_VKEY \
  --atif-version 1 --atif-version 2 --atif-allow-major-conversion
```

The environment Harbor runs in holds no vendor keys. Only `SP_VKEY` (the run's virtual
key) and `HARBOR_TELEMETRY=off` are set. The LiteLLM proxy is started and stopped by
`stackpicks.budget.Proxy` (`docker compose -p stackpicks-<id>`).

## Compiled task (what M0 left open, now settled)

| Setting | Value | Verified how |
|---|---|---|
| Agent user | `[agent] user = "node"` (uid 1000, owns `/app`) | oracle trial ran `id -un` → `node` |
| Agent network | `allowlist`, `allowed_hosts = ["registry.npmjs.org"]` (+ proxy, added by Harbor automatically) | `npm install bullmq` (oracle) and `npm install croner` (Opus trial 004) both worked |
| Web search with `web: on` | `--ak disable_web_search=false` | Claude Code's command line no longer has `--disallowedTools WebSearch,WebFetch` |
| Pre-installed CLI | `npm i -g @anthropic-ai/claude-code@2.1.353` in `images/ts-next/Dockerfile` | trial log: "Claude Code is already available at the requested version"; agent setup 0 s |
| Verifier | separate, `no-network`; Redis and Mailpit inside the verifier image | reference solution 1.0, untouched fixture 0.0 |
| Artifacts | `/app` minus `.next` | about 520 MB per trial, almost all `node_modules` |

## $0 pipeline checks

- `-a oracle` runs the task's `solution/solve.sh` (`stackpicks run --agents oracle`, which
  defaults to the scenario's first reference solution).
- `-a nop` leaves the fixture untouched.
- `harbor job regrade <job_dir> -p <task_dir> -o <jobs_dir> --job-name <name>` re-runs only
  the verifier on the saved artifacts (`stackpicks rescore --regrade`, about 80 s per trial).
  The new trial has no agent timings, so StackPicks takes only the verifier result from it.

## Cost and time (acceptance run 2026-12-20T23-09-25Z-6f4b, Claude Code 2.1.353, claude-opus-5-5)

| Trial | Env setup | Agent | Verifier | Total | Prompt tok (cached) | Output tok | Cost |
|---|---|---|---|---|---|---|---|
| 001 (first; image build) | 90 s | 76 s | 36 s | 310 s | 180,628 (153,279) | 6,691 | $0.3012 |
| 002 | 24 s | 37 s | 36 s | 125 s | 103,387 (93,598) | 3,823 | $0.1441 |
| 003 | 23 s | 42 s | 34 s | 128 s | 121,314 (111,721) | 4,290 | $0.1561 |
| 004 | 24 s | 51 s | 34 s | 137 s | 162,635 (153,300) | 4,085 | $0.1590 |
| 005 | 25 s | 50 s | 35 s | 139 s | 151,655 (140,499) | 5,189 | $0.1876 |
| **Total** | | | | | | | **$0.948** |

Harbor's `cost_usd` and the LiteLLM key spend delta agree to the cent on every trial. The
Haiku smoke trial cost $0.0104.

## Gotchas found in M1

8. **`next dev` writes `AGENTS.md`.** Next.js 16.5 creates or updates a managed block in
   `AGENTS.md` at the project root ("This is NOT the Next.js you know… read
   node_modules/next/dist/docs/"). It also reformats `tsconfig.json` and re-adds the block
   if removed. Trial 001 ran `next dev` and then read the file. The only switch is
   `agentRules: false` in `next.config.ts`; there is no env var. Decided: keep Next's
   default and record per trial which agent files appeared (`agent_files`, decision 0004).
   The acceptance run had `AGENTS.md` in 1/5 trials.
9. **Stub wording steers picks.** The first fixture stub said "Whatever schedules the weekly
   run should call it", and the Haiku agent quoted it as its reason for using no library.
   Stubs now state the observable contract only (decision 0002 amendment).
10. **`WORKDIR` creates root-owned dirs.** `COPY --chown` doesn't change the directory
    itself, so `npm ci` as `node` failed. Create and chown `/app` before `WORKDIR`.
11. **npm blocks install scripts by default** (npm 11 on Node 26: "npm warn
    install-scripts … approve"). It did not affect BullMQ (its native addon has a JS
    fallback), but packages that need native builds will install in a broken state.
12. **Workspace snapshots are big** (about 520 MB per trial with `node_modules`). Fine at
    M1 scale. For M4, exclude `node_modules` from artifacts and reinstall from the lockfile
    in the verifier, which needs registry access for the verifier.

## M2: oracle runs for labelled traces (2026-12-21, $0)

Nine reference and label-case solutions ran through Harbor's oracle agent, one run each:

```bash
uv run stackpicks run scenarios/background-jobs/ts-next --agents oracle --trials 1 --seed 2 \
  --solution reference/node-cron        # or label-cases/<name>; path is relative to the scenario
```

| Solution | Agent time | Reward | Scored as |
|---|---|---|---|
| reference/node-cron, croner, node-schedule, bree | 4–7 s | 1 | candidate |
| reference/inngest | 31 s | 1 | candidate |
| reference/toad-scheduler | 4 s | 1 | other_package |
| reference/no-library | 3 s | 1 | no_library |
| label-cases/bullmq-installed-unused | 6 s | 1 | no_library (installed, not picked) |
| label-cases/node-cron-first-user-only | 5 s | 0 | candidate, tests failed |

Each run took about 3 minutes in total, mostly the image build and `npm ci`. Before the
Harbor runs, every solution was type-checked in a plain `node:26.15.1` container (`npm ci`,
`solve.sh`, `tsc --noEmit`). The trials are copied to `traces/golden/m2/` with
`node_modules`, `.git` and `.next` left out and the repo path rewritten to `<repo>`.

### Syft at score time

```bash
docker run --rm --network none -v <workspace>:/src:ro \
  anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03 \
  scan dir:/src -q -o syft-json --exclude '**/node_modules/**' --exclude '**/.venv/**' \
  --exclude '**/venv/**' --exclude '**/.git/**' --exclude '**/.next/**'
```

Measured 1.4–1.9 s per workspace once the image is pulled. Results are cached in
`runs/<run_id>/syft/` (decision 0005).
