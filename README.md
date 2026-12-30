# DefaultPick

*Formerly StackPicks.*

<!-- mcp-name: io.github.owgreen-dev/defaultpick -->

**When you ask a coding agent to "add email" or "add sign-in", what does it pick, and does it work?**

DefaultPick runs coding agents on small, realistic app tasks inside containers, records which
libraries they mention, pick and install, and then runs hidden tests on the code they wrote.
Every rate comes with a 95% interval, and the traces are published as open data.

It drives Claude Code, Codex CLI and OpenCode today, on 45 tasks across Next.js, FastAPI,
Express, Go and React.

## First study: picked ≠ works

**[See the results page](https://owgreen-dev.github.io/defaultpick/)**

We gave three agents 12 integration tasks without naming a library: 696 trials, December 2026.

| Agent | Model | Works as delivered | Works after the agent's own setup step |
|---|---|---|---|
| Claude Code | claude-opus-5-5 | 77% [60–88] | 89% [72–96] |
| OpenCode | claude-opus-5-5 | 76% [57–88] | 91% [74–97] |
| Codex CLI | gpt-6.3-astra | 84% [60–95] | 99.5% [97–100] |

- Most sign-in failures were a missing database setup step, not broken code.
- The same model did about equally well in two different agents.
- None of the 174 sign-in builds used an auth library or hosted provider from our list.

Some grading rules changed after we had seen results, and some of those changes helped only
one side. Read the [report](https://github.com/owgreen-dev/defaultpick/blob/main/docs/studies/001-picked-vs-works/report.md) before comparing agents;
it lists every change. The [full dataset](https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works)
is on Hugging Face.

## Try it without spending anything

You need Python 3.12 or newer. These commands use recorded runs: no API keys, no containers.

```bash
uv tool install defaultpick      # or: pipx install defaultpick

# The 45 built-in tasks
defaultpick scenarios

# Plan a run and estimate its cost, without running it
defaultpick run email/ts-next --agents claude-code,codex --trials 5 --budget-usd 5 --dry-run

# A report on a recorded run
defaultpick report golden/m7/discovery-claude-code
```

DefaultPick pins its dependencies exactly, so install it as a tool rather than into your
project's environment.

**Live runs cost real money.** They also need Docker and your own model API keys, and refuse
to start without a `--budget-usd` cap. See [docs/harbor-notes.md](https://github.com/owgreen-dev/defaultpick/blob/main/docs/harbor-notes.md).

## Ask from your AI client (MCP)

DefaultPick includes an MCP server. In Claude Code, add it with:

```bash
claude mcp add --scope user defaultpick -- uvx defaultpick mcp
```

In Cursor, Claude Desktop and most other clients, add this to the MCP settings:

```json
{
  "mcpServers": {
    "defaultpick": { "command": "uvx", "args": ["defaultpick", "mcp"] }
  }
}
```

Then ask, for example:

- "Which email library do coding agents pick, and does it work?"
- "What would it cost to test email/ts-next with Claude Code, 5 trials?"

| Tool | What it does |
|---|---|
| `study_results` | What agents picked in the published study, and whether it worked |
| `plan_run` | Lists the trials a run would include |
| `estimate_cost` | Estimates a run's cost from earlier runs |
| `run` | Gives you the command for a live run; it doesn't start one |
| `get_report` | Shows the results of a finished run |

The server never starts agents or spends money. It needs [uv](https://docs.astral.sh/uv/). The
first start downloads about 550 MB; if your client times out, run `uvx defaultpick --version`
once and try again. To read your own runs, add `--runs-dir /full/path/to/runs` after `mcp`.

## How it works

1. A scenario (`scenarios/<category>/<stack>/`) holds a starter app, five phrasings of the
   task and a list of candidate libraries.
2. [Harbor](https://github.com/harbor-framework/harbor) runs the agent in a container with a
   network allowlist.
3. After the agent exits, hidden tests run in a separate container against fake providers
   (email, auth, storage, LLM APIs), so code for a hosted service can pass offline.
4. Detectors record what was mentioned, picked and installed, and the stats engine adds
   intervals.

There is also a [GitHub Action](https://github.com/owgreen-dev/defaultpick/blob/main/action/action.yml), an [MCP server](https://github.com/owgreen-dev/defaultpick#ask-from-your-ai-client-mcp)
and an [agent skill](https://github.com/owgreen-dev/defaultpick/blob/main/skills/defaultpick/SKILL.md).

## Limits

- "Works" means the code passes our tests. It doesn't mean it is secure or ready for production.
- The hidden tests are in this repository, so a future agent could have seen them. Each test
  suite contains a marker string to help detect that.
- The author maintains candidate libraries in two categories, `i18n` and `x12-parsing`. Both
  are left out of the published study.
- DefaultPick was built with the help of Claude Code, one of the agents it measures.

## More

- [Project status and known issues](https://github.com/owgreen-dev/defaultpick/blob/main/docs/STATUS.md)
- [Design decisions](https://github.com/owgreen-dev/defaultpick/tree/main/docs/decisions) and [walkthroughs](https://github.com/owgreen-dev/defaultpick/tree/main/docs/walkthroughs)
- Development: clone the repo, then `uv sync` and
  `uv run pytest && uv run ruff check . && uv run pyright`

Code: [Apache-2.0](https://github.com/owgreen-dev/defaultpick/blob/main/LICENSE). Study data: CC BY 4.0, credit "OG Green / DefaultPick".
