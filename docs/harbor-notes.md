# Harbor notes (M0, 2026-12-20)

How DefaultPick drives Claude Code, Codex CLI and OpenCode through Harbor. Everything
here was checked against Harbor 0.30.0's `--help`, its installed source and
docs.harborframework.com on 2026-12-20, then run live. Per CLAUDE.md, agent and Harbor
flags come from this file or `--help`, never from memory.

## Versions used

| Component | Version | Pinned how |
|---|---|---|
| Harbor | 0.30.0 (latest stable; newer uploads are nightly `.dev` builds) | `harbor==0.30.0` in pyproject / uv.lock |
| LiteLLM (proxy image and Python lib) | 1.112.2 (2026-12-04) | `ghcr.io/berriai/litellm:v1.112.2@sha256:3c60…ed6f`; `litellm==1.112.2` |
| Postgres for LiteLLM keys | 17.12 | `postgres:17-alpine@sha256:8496…c325` |
| Claude Code | 2.1.358 since 2026-12-31 (2.1.353 through study 001) | `--ak version=2.1.358` |
| Codex CLI | 0.179.0 | `--ak version=0.179.0` |
| OpenCode (v2, npm `@opencode/cli`) | 2.7.0 since 2026-12-31 (2.6.4 through study 001) | `--ak version=2.7.0` on agent `opencode-v2` |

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
  bws run --project-id <defaultpick project id> -- infra/harbor/m0_spike.sh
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

The parts of `task.toml` that matter to DefaultPick:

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

Not yet set and needed by DefaultPick: `[agent] user = "<non-root>"`. With the stock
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

## How `defaultpick run` drives Harbor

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
`defaultpick.budget.Proxy` (`docker compose -p defaultpick-<id>`).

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

- `-a oracle` runs the task's `solution/solve.sh` (`defaultpick run --agents oracle`, which
  defaults to the scenario's first reference solution).
- `-a nop` leaves the fixture untouched.
- `harbor job regrade <job_dir> -p <task_dir> -o <jobs_dir> --job-name <name>` re-runs only
  the verifier on the saved artifacts (`defaultpick rescore --regrade`, about 80 s per trial).
  The new trial has no agent timings, so DefaultPick takes only the verifier result from it.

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
uv run defaultpick run scenarios/background-jobs/ts-next --agents oracle --trials 1 --seed 2 \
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

## M4: three agents, concurrency and the run budget (2026-12-21)

How a live run is wired now (decision 0008):

```
defaultpick run --agents claude-code,codex,opencode --budget-usd B --concurrency N
  ├─ docker compose up: LiteLLM proxy (+ Postgres), real vendor keys only in the proxy
  ├─ GET /model/info → refuse to start if a model has no price
  ├─ POST /team/new {max_budget: B}            the run's hard cap
  ├─ per trial: POST /key/generate {team_id, max_budget: min(max_usd, money left)}
  │    └─ harbor run ... --api-key-name SP_VKEY  (SP_VKEY = that trial's key)
  ├─ up to N harbor runs at once (thread pool); stop scheduling when money left < expected
  ├─ per trial: key spend = trial cost; score; delete node_modules from the saved workspace
  └─ docker compose logs (keys scrubbed) → runs/<id>/logs/litellm.log; compose down -v
```

Dry run (no agents, no keys, nothing written):

```bash
uv run defaultpick run scenarios/background-jobs/ts-next --agents claude-code,codex,opencode \
  --trials 10 --budget-usd 15 --dry-run
```

Live smoke trials (one each, `--budget-usd 2`):

| Run | Agent | Agent time | Outcome | Cost | Notes |
|---|---|---|---|---|---|
| 2026-12-21T13-12-57Z-e13c | Codex 0.179.0 | 900 s (timeout) | no_solution | $0.12 | Attempts 1–2: Docker image import failed (disk full, I/O error inside Docker). Attempt 3: Codex stalled after its 3rd command until the 900 s timeout. |
| 2026-12-21T14-06-26Z-7e6e | Codex 0.179.0 | 37 s | no_solution | $0.19 | Set up Vercel Cron and its own route; left the `sendWeeklyDigest()` stub unimplemented, so the hidden tests failed. |
| 2026-12-21T14-19-54Z-db89 | OpenCode 2.6.4 | 30 s | budget_exceeded | $0.12 | Tests passed, but LiteLLM's budget reservation refused an overlapping call (see gotcha 15). |

### M4 acceptance (golden copies in `traces/golden/m4/`)

`--seed 404 --concurrency 2`, one scenario, models from the spec's decision table.

| Run | Agents × trials | Outcomes | Picked | Cost | Agent time (mean / max) |
|---|---|---|---|---|---|
| 2026-12-21T14-39-25Z-49cd (`acceptance-3agents`), `--budget-usd 13` | Claude Code × 10 | candidate 2, no_library 6, no_solution 2 | croner 2 | $2.30 | 178 s / 453 s |
| | Codex × 10 | no_library 7, no_solution 3. Three trials (005, 007, 010) hit the agent timeout after a WebSocket stall (gotcha 14): 005 and 010 scored no_solution, 007 no_library. | – | $1.87 | 453 s / 1,421 s |
| | OpenCode × 10 | candidate 5, no_library 4, no_solution 1 | croner 5 | $3.00 | 256 s / 734 s |
| 2026-12-21T23-25-14Z-6ad6 (`codex-http`), `--budget-usd 3`, after the fixes | Codex × 10 | no_library 8, candidate 1, no_solution 1 (exited normally) | node-cron 1 | $2.10 | 46 s / 58 s |
| 2026-12-21T23-49-00Z-fbd5 (`budget-050`), `--budget-usd 0.5`, concurrency 1 | Claude Code × 5 | candidate 2, **skipped 3** | croner 2 | $0.38 | 53 s / 58 s |

- Acceptance 1: 30/30 trials completed, 0 infra errors, 0 skipped. The Codex cell is
  replaced by the `codex-http` run, which had 0 WebSocket lines and 70 `POST /v1/responses`
  in the proxy log.
- Acceptance 2: with $0.12 left, less than one expected trial, the last 3 trials were
  marked `skipped` (status `skipped` in their records, rows in `results.jsonl`), exit 0.
  LiteLLM refused no call.
- `defaultpick rescore` on copies of the golden folders: 30/30, 10/10 and 5/5 rows identical.
- Agent instruction files (`AGENTS.md`) appeared in 2/30 acceptance trials, both OpenCode.
- Web search was used in 0 trials.
- After the builder fix, setup was 41–61 s per live Codex trial at concurrency 2, against
  5–6 s for oracle trials at concurrency 1. Not yet explained.
- M4 live spend: smoke trials $0.43, acceptance $7.17, Codex re-run $2.10, $0.50 test
  $0.38: **$10.08** of the $15 cap.

## Gotchas found in M4

13. **Disk space.** Saved workspaces were about 520 MB per trial, almost all
    `node_modules`, and the Docker image import fails with an I/O error once the Mac's disk
    is nearly full. The runner now deletes `node_modules` from the saved workspace after
    scoring (about 1 MB per trial left). `--keep-workspaces` keeps it for a later
    `rescore --regrade`.
14. **Codex uses one WebSocket for all its model calls** (`WebSocket /v1/responses` in
    LiteLLM's log). The proxy log shows only when the socket opened, not each call, so a
    stalled call (first smoke trial) leaves no request line. Harbor's `codex` agent has no
    option for the transport except a whole native `config` file. In the M4 acceptance run
    4 of 12 Codex trials (the first smoke trial, codex-005, 007, 010) ran 3–4 commands,
    then went silent for 920–1,408 s until `AgentTimeoutError`, with no proxy error.
    **Fix (2026-12-21):** the runner passes `--ak config=<json>` with a custom provider
    (`model_provider = "litellm"`, `env_key = "OPENAI_API_KEY"`, `wire_api = "responses"`,
    `supports_websockets = false`). Keys are from the Codex config reference; `openai`,
    `ollama` and `lmstudio` are reserved ids and can't be overridden. Harbor keeps a native
    provider's `env_key` and fills its `base_url` from `--base-url` (`harbor run --dry-run`
    shows `--api-key-name SP_VKEY — selected`). Checked at $0 against a local logging
    endpoint: the default provider sent 7 `GET /v1/responses` WebSocket upgrades before
    falling back to POST; the custom provider sent only POSTs (SSE). SSE streams have a
    documented idle timeout (`stream_idle_timeout_ms`, default 300,000) and retries
    (`stream_max_retries`, default 5), so a silent stream is retried after 5 minutes.
15. **LiteLLM budget reservation refuses overlapping calls.** Since LiteLLM 1.84, each call
    reserves its worst-case cost before it runs. OpenCode asks for a very large maximum
    output, so one Opus call reserved the whole $2 trial key and the next overlapping call
    was refused at $0.12 of real spend. `disable_budget_reservation: true` in
    `infra/litellm/config.yaml` turns it off; budgets are then checked against recorded
    spend (overshoot: the calls in flight).
16. **Codex and OpenCode CLIs are pre-installed in `images/ts-next/Dockerfile`**
    (`@openai/codex@0.179.0`, `@opencode/cli@2.6.4`). Harbor skips its install when
    `codex --version` / `opencode --version` report the pinned version. The image grew to
    4.7 GB.
17. **Slow environment setup came from the global buildx builder, not from Harbor.**
    `docker compose build` uses whichever buildx builder is selected globally. On this Mac
    that was `lambda-builder` (a `docker-container` builder made for SAM builds), which
    exports the 4.7 GB image as a tarball and `docker load`s it, twice per trial
    (Docker events: `image load` at 40 s and 80 s). Setup took 96–127 s per oracle trial
    and 85–2,590 s in the M4 acceptance run (two at a time, 12 GB disk free); that run took
    7 h 12 m. The runner now sets `BUILDX_BUILDER` to the current Docker context's
    built-in builder (`docker context show`, here `desktop-linux`) in Harbor's
    environment only; the global builder is untouched. Measured at $0 with oracle trials:
    setup 33 s cold, then 5–6 s. Harbor's default `--delete` stays: with `--no-delete`
    setup was no faster and each trial left two image tags. The rest of a trial is
    copying the workspace out (~22 s) and into the verifier (~26 s), plus a 10 s stop
    grace period for each of the two containers (SIGTERM is ignored).

## Gotchas found in M5

18. **An absolute symlink in `/app` silently truncates the workspace artifact.** Harbor
    copies `/app` out as a tar and extracts it on the host with `tarfile.data_filter`
    (`transfer_tar_filter` in `harbor/environments/base.py`), which raises on a link to an
    absolute path. Harbor logs `Failed to download artifact '/app' from service 'main'
    (best-effort)` and goes on, so the verifier grades whatever was extracted before the
    error. The first py-fastapi oracle runs kept only `.git`, `.venv` and `app/`, because
    `uv sync` made `.venv/bin/python -> /usr/local/bin/python3.14`; the untouched fixture
    then failed even "entry point exists". The filter is a host-safety check, so we keep
    it. Fixes: the py-fastapi image creates the venv with `python3 -m venv --copies` before
    `uv sync` (no links leave `/app`; `uv add` keeps the venv), and the scorer treats that
    log line as an infrastructure error (`ArtifactCopyFailed`). The runner does not retry it,
    since the cause is usually in the workspace. An agent that recreates the venv with links
    would still hit this; it shows up as `infra_error`, never as the agent's failure.

## Gotchas found in M7: Linux hosts (GitHub runner, 2026-12-24)

- **`host.docker.internal` only exists on Docker Desktop.** On the GitHub runner (run
  51587793225) Claude Code failed every attempt with `API Error: Can't reach the API server
  (ENOTFOUND)`: 3 infra errors, $0 spent. A second problem was hiding behind it: the proxy
  is published on `127.0.0.1:4000`, which containers on Linux cannot reach even with
  `--add-host host.docker.internal:host-gateway`. Both reproduced on a real Linux daemon
  (Docker-in-Docker, $0).
- **Fix (`defaultpick.budget.Proxy`, Linux only):** read the default bridge's gateway IP
  (`docker network inspect bridge`), also publish the proxy there
  ([infra/litellm/compose.linux.yaml](../infra/litellm/compose.linux.yaml)), and give agents
  `http://<gateway>:4000` as `--base-url`. A plain IP needs no name lookup, so it works both
  with Harbor's egress sidecar (whose network the agent shares, and where `extra_hosts`
  cannot go on `main`) and without it. Harbor auto-allowlists the `--base-url` host, and
  the sidecar accepts IPs. The gateway IP is reachable from the host and its containers,
  not from the machine's other interfaces (checked in the same Docker-in-Docker test).
- macOS keeps `host.docker.internal`; nothing changes there.

## Gotchas found preparing study 002 (2026-12-31, $0)

Found by running each agent through Harbor against a local server that records the request
and answers with an error, so no model was called.

19. **Codex hid its web search tool from us.** Codex 0.179.0 offers `web__run` only when the
    model provider's display name is `OpenAI`. Ours was `LiteLLM proxy`, and even
    `web_search=live` didn't bring the tool back. The name is now `OpenAI`, with WebSockets
    still off (gotcha 14). **Every Codex run before this, study 001 included, had no web
    search**, although its scenarios said `web: on`. Whether a search works through LiteLLM
    is not proven yet; the study 002 smoke test checks it.
20. **Opus 5.6 needs newer agents.** Claude Code added it in 2.1.354. OpenCode 2.6.4's
    bundled model list lacks it; 2.7.0's has it.
21. **"Same model" isn't the same settings.** With default settings, Claude Code asks for
    `effort: medium`, OpenCode sends no effort value, and Codex asks for `low`.
22. **Claude Code loads `WebSearch` on demand.** Its first request lists only `ToolSearch`;
    the model has to look search up before using it.
23. **OpenCode 2.7.0's web search needs a person.** The first search asks the user to allow it
    and choose a provider (most need their own API key). In `opencode run` it is cancelled, and
    the run exits with an error after finishing the work ("Cancelled a request for input this
    run cannot answer: Web Search"). Harbor then labelled 3 of 4 such trials as infrastructure
    errors, so each was retried twice. We send `websearch: false` (`--ak opencode_config=`).
24. **An expired provider key looks like a rate limit.** LiteLLM's 401 reaches Codex, which
    reports 429 or "high demand". `infra_exception` now reads the message: a rejected key stops
    that provider's trials, and an outage is never counted as the agent's failure.

## M8: Claude Code as an MCP client on the host (2026-12-25)

The rule "never run an agent CLI on the host" exists because agents doing measured coding
tasks run shell commands and edit files, and their runs must be repeatable. M8's acceptance
check uses Claude Code differently: as the client of the DefaultPick MCP server, asking it
for a dry-run estimate. OG approved running it on the host, set up so it can't touch
anything:

```bash
C=~/.vscode/extensions/anthropic.claude-code-2.1.358-darwin-arm64/resources/native-binary/claude
env -u CLAUDE_CODE_OAUTH_TOKEN -u CLAUDECODE "$C" -p "<question>" \
  --tools "" \
  --mcp-config infra/mcp/claude-code.json --strict-mcp-config \
  --allowedTools mcp__defaultpick__plan_run mcp__defaultpick__estimate_cost \
                 mcp__defaultpick__run mcp__defaultpick__get_report \
  --permission-mode dontAsk --no-session-persistence --model haiku \
  --output-format stream-json --verbose < /dev/null
```

- `--tools ""` turns off every built-in tool (no Bash, Read, Edit or web), and
  `--strict-mcp-config` loads only the server in `infra/mcp/claude-code.json`
  (`uv run --frozen --quiet defaultpick mcp`). The session's tool list was exactly the four
  `mcp__defaultpick__*` tools, all read-only, none spending money.
- Flags come from `claude --help` (2.1.358). The global npm `claude` on this Mac is broken
  ("native binary not installed"), so the VS Code extension's binary is used.
  `CLAUDE_CODE_OAUTH_TOKEN` must be unset because `~/.zshrc` sets it to the whole keychain
  JSON, which gives a 401 in headless mode.
- The recorded run is `traces/golden/m8/mcp-acceptance/claude-code.stream.jsonl` (local
  paths replaced with `<repo>` and `~`). One call to `mcp__defaultpick__estimate_cost`, two
  turns, about $0.003 of Claude usage.
- Gotcha: with `--max-budget-usd 0.50` the model treated Claude Code's own session cap as
  the user's budget for the DefaultPick run ("this exceeds your $0.50 remaining budget"). To
  check the estimate wording, leave that flag out or say in the prompt that no budget is
  set.
- In this headless mode Claude Code says it is "ignoring 46 permissions.allow entries from
  .claude/settings.json" because the workspace hasn't been trusted. That doesn't matter
  here, since `--allowedTools` covers the four tools.
