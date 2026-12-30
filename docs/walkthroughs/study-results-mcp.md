# Study results over MCP

*2026-12-30T13:57:40Z by Showboat 0.6.1*
<!-- showboat-id: 0eb246af-62d1-4d35-a5bb-35e8a766ce70 -->

An AI client connected to DefaultPick can now answer "which library do agents pick for X, and does it work?" from the published study: 696 trials, 12 tasks, three agents. It costs nothing and needs no keys.

- **[src/defaultpick/published.py](../../src/defaultpick/published.py)** turns the study's saved `study.json` into names, counts, intervals and caveats. The results page ([web/build.py](../../web/build.py)) uses the same names and counts, so the two cannot disagree.
- **[src/defaultpick/mcp_server.py](../../src/defaultpick/mcp_server.py)** offers it as the read-only tool `study_results(area, agent)`, next to the four existing tools.
- **[server.json](../../server.json)** describes the server for the MCP Registry.

The choices are in [decision 0024](../decisions/0024-study-results-over-mcp.md).

## Ask the real server

This starts `defaultpick mcp` as a separate process and talks to it the way an AI client does.

```bash
cat > "${TMPDIR:-/tmp}/ask.py" <<"PY"
import sys, anyio
from mcp import Client, StdioServerParameters

async def main():
    async with Client(StdioServerParameters(command="uv", args=["run", "-q", "defaultpick", "mcp"])) as c:
        print("tools:", ", ".join(t.name for t in (await c.list_tools()).tools))
        r = (await c.call_tool("study_results", {"area": "email"})).structured_content
        print("email:", r["picked_listed_product"], "of", r["trials"], "builds used a listed product")
        for p in r["products"]:
            print(" ", p["product"], "picked", p["picks"], "| worked", p["worked"], "| called the API directly", p["called_api_directly"])
        print("  built with:", r["built_with"])
        for t in r["tasks"][-3:]:
            print(" ", t["task"], t["agent"], t["works"]["rate"])
        r = (await c.call_tool("study_results", {"area": "Sign-in", "agent": "Codex CLI"})).structured_content
        for t in r["tasks"]:
            print(t["task"], "| as delivered", t["works"]["rate"], "| after setup", t["works_after_setup"]["rate"])
        for bad in ("payments", "background-jobs"):
            e = await c.call_tool("study_results", {"area": bad})
            print("refused:", e.content[0].text.split(" Areas:")[0])

anyio.run(main)
PY
uv run -q python "${TMPDIR:-/tmp}/ask.py" 2>/dev/null
```

```output
tools: plan_run, estimate_cost, run, get_report, study_results
email: 88 of 174 builds used a listed product
  Resend picked 83 | worked 73 | called the API directly 81
  Nodemailer picked 4 | worked 4 | called the API directly 0
  Postmark picked 1 | worked 1 | called the API directly 1
  built with: {'listed product': 88, 'another package': 5, 'own code': 77, 'no solution': 4}
  email/ts-next claude-code 60% [39-78]
  email/ts-next codex 100% [82-100]
  email/ts-next opencode 85% [64-95]
auth/py-fastapi | as delivered 33% [16-56] | after setup 94% [74-99]
auth/ts-next | as delivered 39% [20-61] | after setup 100% [82-100]
auth/ts-node-api | as delivered 33% [16-56] | after setup 100% [82-100]
refused: Error executing tool study_results: 'payments' is not in the published study.
refused: Error executing tool study_results: 'background-jobs' is a built-in DefaultPick task but has no published results.
```

## What travels with the numbers

Every answer includes the caveats and links, because a client may otherwise show a bare percentage.

```bash
uv run -q python -c "
from pathlib import Path
from defaultpick.published import study_results
r = study_results(Path(\".\"), \"email/ts-next\")
print(*[\"- \" + n for n in r[\"notes\"]], sep=\"\n\")
print(*r[\"links\"].values(), sep=\"\n\")
"
```

```output
- Agents were given ordinary tasks that named no library. 'Listed product' means a library or service on the study's candidate list for that task.
- 'worked' and 'works' mean the code passed the study's hidden tests as delivered, not that it is secure or ready for production.
- works_after_setup also counts code that passed once the agent's own documented setup step was run. It is null where no trial needed that check.
- Agent numbers are not a ranking: some grading rules changed after results were seen, some of those changes helped only one side, and the models differ (Claude Code ran claude-opus-5-5; Codex CLI ran gpt-6.3-astra; OpenCode ran claude-opus-5-5).
- Rates come with 95% intervals. Quote the interval with the rate; most are wide.
- Claude Code helped build DefaultPick and is one of the agents measured.
https://owgreen-dev.github.io/defaultpick/
https://github.com/owgreen-dev/defaultpick/blob/main/docs/studies/001-picked-vs-works/report.md
https://huggingface.co/datasets/owgreen-dev/defaultpick-picked-vs-works
```

## Checks

The first group checks the tool against the report's numbers. The second keeps the registry listing, the README and the package version in agreement.

```bash
for t in test_study_results test_registry; do uv run -q pytest tests/$t.py 2>&1 | tail -1 | grep -oE "[0-9]+ passed"; done
```

```output
29 passed
5 passed
```
