---
license: cc-by-4.0
language:
- en
pretty_name: "DefaultPick 001: picked vs works"
tags:
- coding-agents
- benchmark
- code-generation
- agent-trajectories
size_categories:
- n<1K
configs:
- config_name: results
  default: true
  data_files:
  - split: train
    path:
    - run-a/results.jsonl
    - run-b/results.jsonl
---

# DefaultPick 001: picked vs works

*DefaultPick was called StackPicks when these runs were made and exported, so the run folders
still use that name.*

What three coding agents built when asked to add an integration **without being told which
library to use**, and whether it passed hidden tests. 696 trials on 12 tasks (email, sign-in,
file storage, LLM calls, feature flags) in Next.js, FastAPI, Express and Go, December 2026.

- **Report:** https://github.com/owgreen-dev/defaultpick/blob/main/docs/studies/001-picked-vs-works/report.md
- **Code, tasks and tests:** https://github.com/owgreen-dev/defaultpick

| Folder | Agents | Model | Trials |
|---|---|---|---|
| `run-a/` | Claude Code 2.1.353, OpenCode 2.6.4 | claude-opus-5-5 | 480 |
| `run-b/` | Codex CLI 0.179.0 | gpt-6.3-astra | 216 |

## Load it

```python
from datasets import load_dataset

rows = load_dataset("owgreen-dev/defaultpick-picked-vs-works", split="train")
```

The table holds one row per trial. The agents' full step-by-step records are in
`run-*/trajectories/`, as ATIF v1 (`<trial_id>.json`) and, where available, ATIF v2
(`<trial_id>.atif.jsonl`).

## Main columns

| Column | Meaning |
|---|---|
| `scenario_id` | Task and stack, such as `email/ts-next` |
| `prompt_id`, `persona` | Which phrasing and tone the agent got |
| `agent`, `agent_version`, `model` | What ran |
| `mentioned`, `picked`, `installed` | Candidate libraries named, used in the code, and added as dependencies |
| `picked_via` | `package`, or `http` when the code calls the provider's API directly |
| `outcome` | `candidate`, `other_package`, `no_library` (own code that passed) or `no_solution` (failed without adding a library) |
| `entry_changed` | Whether the agent changed the file it was asked to fill in. `no_solution` with `true` means its own code failed; the report counts that as own code |
| `tests_passed` | Passed the hidden tests exactly as delivered |
| `tests_passed_after_setup` | Result after the agent's own setup step or start-up code ran; empty when there was no such second attempt |
| `used_by_check` | The picked library is the code the tests exercised |
| `turns`, `tokens_in`, `tokens_out`, `usd`, `wall_s` | Size, cost and duration |

In the report, a trial "works" when `tests_passed` is true and, if the agent picked a
candidate library, `used_by_check` is true too.

## Read before using

- **The grading changed after results were seen.** The rows hold the final grading. The first
  grading and the reason for each change are in the code repository, next to the report.
- **"Works" means it passes our tests** against fake providers, not that it is secure or ready
  for production.
- Codex runs a different model, so differences between it and the other two can come from the
  model, the agent or both.
- 18 to 20 trials per agent and task: only large differences are reliable.
- 16 values that a secret scanner flagged, all test data such as session tokens from the
  agents' own trial runs, are replaced with `[redacted]`. The agents' final code is not
  included, apart from what appears in the trajectories.
- DefaultPick was built with the help of Claude Code, one of the agents measured.

## License

CC BY 4.0, credit "OG Green / DefaultPick". Trajectories contain output from third-party agents
and models, whose own terms may also apply.
