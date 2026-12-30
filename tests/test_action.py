"""The composite GitHub Action (M7): action/action.yml plus action/run.sh.

Offline and $0: run.sh is driven with a fake `defaultpick run` that replays the recorded M4
run; reports and compare go through the real CLI.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / "action" / "action.yml"
RUN_SH = ROOT / "action" / "run.sh"
M4 = ROOT / "traces" / "golden" / "m4" / "acceptance-3agents"
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def _action() -> dict[str, Any]:
    return yaml.safe_load(ACTION.read_text())


# --- action.yml ----------------------------------------------------------------------------


def test_action_is_composite_and_documented() -> None:
    a = _action()
    assert a["runs"]["using"] == "composite"
    assert a["name"] and a["description"]
    for name, spec in a["inputs"].items():
        assert spec.get("description"), name


def test_every_third_party_action_is_pinned_by_sha() -> None:
    uses = [s["uses"] for s in _action()["runs"]["steps"] if "uses" in s]
    assert uses
    for u in uses:
        assert PINNED.match(u), u
    text = ACTION.read_text()
    for line in text.splitlines():
        if "uses:" in line:
            assert re.search(r"# v\d", line), f"tag comment missing: {line}"


def test_budget_is_required_and_no_secret_is_an_input() -> None:
    inputs = _action()["inputs"]
    assert inputs["budget-usd"]["required"] is True
    for name in inputs:
        assert not re.search(r"api-?key|token|secret|password|credential", name), name


def test_every_input_reaches_run_sh() -> None:
    a = _action()
    [step] = [
        s
        for s in a["runs"]["steps"]
        if "action/run.sh" in str(s.get("run", "")) or "run.sh" in str(s.get("run", ""))
    ]
    env = step["env"]
    for name in a["inputs"]:
        var = "INPUT_" + name.upper().replace("-", "_")
        if name in {"free-disk", "benchmark", "cache-key"}:
            continue  # used by other steps
        assert env.get(var) == "${{ inputs." + name + " }}", var


def test_outputs_come_from_the_run_step() -> None:
    a = _action()
    for name in ("run-id", "usd-spent", "regressions", "badge-message", "report-dir"):
        assert "steps.run.outputs." + name in a["outputs"][name]["value"]


# --- run.sh with a fake `defaultpick run` ---------------------------------------------------

FAKE = r'''#!{python}
"""Fake defaultpick: `run` replays the M4 golden run; everything else is the real CLI."""
import json, os, shutil, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_SP_LOG"])
with log.open("a") as fh:
    fh.write(json.dumps(args) + "\n")
if args and args[0] == "run":
    runs = Path(args[args.index("--runs-dir") + 1])
    n = len(list(runs.glob("*"))) if runs.exists() else 0
    run_id = f"2027-01-0{{n + 1}}T00-00-00Z-fake"
    dst = runs / run_id
    shutil.copytree("{m4}", dst)
    rows = [json.loads(x) for x in (dst / "results.jsonl").read_text().splitlines()]
    for r in rows:
        r["run_id"] = run_id
        if os.environ.get("FAKE_SP_ALL_FAIL"):
            r["tests_passed"] = False
            r["used_by_check"] = False
        if os.environ.get("FAKE_SP_ALL_PASS"):
            r["tests_passed"] = True
        if os.environ.get("FAKE_SP_ALL_SKIPPED"):
            r.update(outcome="skipped", picked=None, installed=[], mentioned=[],
                     tests_passed=False, used_by_check=False, usd=0.0)
        if os.environ.get("FAKE_SP_ALL_INFRA"):
            r.update(outcome="infra_error", picked=None, installed=[], mentioned=[],
                     tests_passed=False, used_by_check=False, usd=0.0)
    (dst / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"run_id: {{run_id}}  ({{dst}})")
    sys.exit(0)
from defaultpick.cli import app
sys.argv = ["defaultpick", *args]
app()
'''


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    fake = tmp_path / "bin" / "defaultpick"
    fake.parent.mkdir()
    fake.write_text(FAKE.format(python=sys.executable, m4=M4))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "temp").mkdir()
    return {
        "PATH": os.environ["PATH"],
        "HOME": os.environ.get("HOME", str(tmp_path)),
        "DEFAULTPICK_CMD": str(fake),
        "FAKE_SP_LOG": str(tmp_path / "calls.jsonl"),
        "RUNNER_TEMP": str(tmp_path / "temp"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
        "GITHUB_OUTPUT": str(tmp_path / "output.txt"),
        "INPUT_SCENARIOS": "scenarios/background-jobs/ts-next\n",
        "INPUT_AGENTS": "claude-code,codex,opencode",
        "INPUT_TRIALS": "10",
        "INPUT_BUDGET_USD": "5",
        "INPUT_CONCURRENCY": "2",
        "INPUT_PACKAGE": "",
        "INPUT_MODEL": "",
        "INPUT_BADGE_SCENARIO": "",
        "INPUT_BADGE_PACKAGE": "",
        "INPUT_FAIL_ON_REGRESSION": "false",
        "INPUT_MIN_DROP": "0.10",
    }


def _run_sh(env: dict[str, str], **over: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(RUN_SH)], env={**env, **over}, capture_output=True, text=True, timeout=300
    )


def _calls(env: dict[str, str]) -> list[list[str]]:
    return [json.loads(x) for x in Path(env["FAKE_SP_LOG"]).read_text().splitlines()]


def _outputs(env: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in Path(env["GITHUB_OUTPUT"]).read_text().splitlines():
        k, _, v = line.partition("=")
        out[k] = v
    return out


def test_run_sh_maps_inputs_to_the_cli(env: dict[str, str]) -> None:
    res = _run_sh(env)
    assert res.returncode == 0, res.stderr
    run = _calls(env)[0]
    assert run[0] == "run"
    assert run[1] == str(ROOT / "scenarios" / "background-jobs" / "ts-next")
    for flag, value in [
        ("--agents", "claude-code,codex,opencode"),
        ("--trials", "10"),
        ("--budget-usd", "5"),
        ("--concurrency", "2"),
    ]:
        assert run[run.index(flag) + 1] == value
    assert "--package" not in run and "--model" not in run


def test_run_sh_writes_summary_reports_and_outputs(env: dict[str, str]) -> None:
    assert _run_sh(env).returncode == 0
    summary = Path(env["GITHUB_STEP_SUMMARY"]).read_text()
    assert "# DefaultPick report" in summary
    assert "No earlier run in the cache" in summary
    out = _outputs(env)
    assert out["run-id"] == "2027-01-01T00-00-00Z-fake"
    assert out["regressions"] == "0"
    assert float(out["usd-spent"]) == pytest.approx(7.17, abs=0.02)
    report_dir = Path(out["report-dir"])
    for name in ("report.md", "report.json", "report.html", "benchmark.json"):
        assert (report_dir / name).is_file(), name
    hist = Path(env["RUNNER_TEMP"]) / "defaultpick-history" / "last" / "results.jsonl"
    assert hist.is_file()


def test_run_sh_directed_and_badge(env: dict[str, str]) -> None:
    res = _run_sh(
        env,
        INPUT_PACKAGE="croner",
        INPUT_MODEL="anthropic/claude-haiku-5-5",
        INPUT_BADGE_SCENARIO="background-jobs/ts-next",
        INPUT_BADGE_PACKAGE="croner",
    )
    assert res.returncode == 0, res.stderr
    run = _calls(env)[0]
    assert run[run.index("--package") + 1] == "croner"
    assert run[run.index("--model") + 1] == "anthropic/claude-haiku-5-5"
    out = _outputs(env)
    assert out["badge-label"].startswith("agent ")
    assert re.fullmatch(r"\d+% ± \d+", out["badge-message"])
    assert out["badge-color"] in {"blue", "lightgrey"}
    assert (Path(out["report-dir"]) / "badge.json").is_file()


def test_second_run_compares_with_the_cached_one(env: dict[str, str]) -> None:
    assert _run_sh(env).returncode == 0
    Path(env["GITHUB_STEP_SUMMARY"]).unlink()
    Path(env["GITHUB_OUTPUT"]).unlink()
    res = _run_sh(env)
    assert res.returncode == 0, res.stderr
    summary = Path(env["GITHUB_STEP_SUMMARY"]).read_text()
    assert "# DefaultPick compare" in summary
    assert _outputs(env)["regressions"] == "0"
    compare = [c for c in _calls(env) if c[0] == "compare"]
    assert compare and compare[0][1].endswith("defaultpick-history/last")


def test_regression_fails_only_when_asked(env: dict[str, str]) -> None:
    assert _run_sh(env, FAKE_SP_ALL_PASS="1").returncode == 0
    res = _run_sh(env, FAKE_SP_ALL_FAIL="1")
    assert res.returncode == 0, res.stderr
    assert int(_outputs(env)["regressions"]) > 0
    assert _run_sh(env, FAKE_SP_ALL_PASS="1").returncode == 0  # passing baseline again
    res = _run_sh(env, FAKE_SP_ALL_FAIL="1", INPUT_FAIL_ON_REGRESSION="true")
    assert res.returncode == 1
    assert "regression" in res.stderr.lower()
    # reports are still written before failing
    assert Path(_outputs(env)["report-dir"], "report.md").is_file()


def test_missing_budget_stops_before_running(env: dict[str, str]) -> None:
    res = _run_sh(env, INPUT_BUDGET_USD="")
    assert res.returncode == 2
    assert "budget-usd" in res.stderr
    assert not Path(env["FAKE_SP_LOG"]).exists()


def test_scenario_outside_the_library_is_refused(env: dict[str, str]) -> None:
    res = _run_sh(env, INPUT_SCENARIOS="../../etc")
    assert res.returncode == 2
    assert not Path(env["FAKE_SP_LOG"]).exists()


def test_scenario_id_without_prefix_is_accepted(env: dict[str, str]) -> None:
    # badge-scenario takes the id ("email/ts-next"); scenarios takes either form.
    res = _run_sh(env, INPUT_SCENARIOS="background-jobs/ts-next")
    assert res.returncode == 0, res.stderr
    assert _calls(env)[0][1] == str(ROOT / "scenarios" / "background-jobs" / "ts-next")


def test_unknown_scenario_names_both_forms(env: dict[str, str]) -> None:
    res = _run_sh(env, INPUT_SCENARIOS="no-such/stack")
    assert res.returncode == 2
    assert "scenarios/<category>/<stack>" in res.stderr


def test_run_sh_is_shellcheck_clean() -> None:
    sc = shutil.which("shellcheck")
    if sc is None:
        pytest.skip("shellcheck not installed")
    res = subprocess.run([sc, str(RUN_SH)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout


# --- the example workflow the sample repo runs ---------------------------------------------

EXAMPLE = ROOT / "action" / "example" / "defaultpick.yml"


def test_example_workflow_passes_actionlint(tmp_path: Path) -> None:
    lint = shutil.which("actionlint")
    if lint is None:
        pytest.skip("actionlint not installed")
    wf = tmp_path / ".github" / "workflows" / "defaultpick.yml"
    wf.parent.mkdir(parents=True)
    wf.write_text(EXAMPLE.read_text().replace("DEFAULTPICK_SHA", "0" * 40))
    res = subprocess.run(
        [lint, "-shellcheck=", "-pyflakes=", str(wf)], capture_output=True, text=True, cwd=tmp_path
    )
    assert res.returncode == 0, res.stdout + res.stderr


def test_example_workflow_pins_actions_and_takes_keys_from_secrets() -> None:
    text = EXAMPLE.read_text()
    wf = yaml.safe_load(text)
    steps = wf["jobs"]["defaultpick"]["steps"]
    for s in steps:
        if "uses" in s:
            ref = s["uses"].replace("DEFAULTPICK_SHA", "0" * 40)
            assert PINNED.match(ref), ref
    assert "secrets.BWS_ACCESS_TOKEN" in text
    assert "pull_request_target" not in text
    assert wf["permissions"] == {"contents": "read"}
    [sp] = [s for s in steps if "defaultpick/action@" in s.get("uses", "")]
    assert set(sp["with"]) <= set(_action()["inputs"])


def test_setup_uv_works_in_the_action_checkout() -> None:
    """Found on the first GitHub run (2026-12-24): setup-uv looked in the caller's empty
    workspace ("Empty workdir detected", no cache-dependency file)."""
    [uv] = [s for s in _action()["runs"]["steps"] if "astral-sh/setup-uv@" in s.get("uses", "")]
    assert uv["with"]["working-directory"] == "${{ github.action_path }}/.."


def test_all_skipped_run_is_explained_and_skips_the_benchmark(env: dict[str, str]) -> None:
    """Found on the GitHub Haiku check (2026-12-24): the one trial was skipped (no recorded
    cost, so the $2.00 max_usd bound exceeded the $0.50 budget), the benchmark export was
    [] and github-action-benchmark failed the job on it."""
    res = _run_sh(env, FAKE_SP_ALL_SKIPPED="1")
    assert res.returncode == 0, res.stderr
    out = _outputs(env)
    assert out["benchmark-entries"] == "0"
    summary = Path(env["GITHUB_STEP_SUMMARY"]).read_text()
    assert "No valid trials" in summary
    assert "skipped" in summary


def test_run_of_only_infra_errors_fails_the_job(env: dict[str, str]) -> None:
    """Found on the GitHub Haiku check (run 51587793225): the agent could not reach the
    proxy on any attempt, every trial was an infra error, and the job still went green."""
    res = _run_sh(env, FAKE_SP_ALL_INFRA="1")
    assert res.returncode == 1
    assert "::error::" in res.stdout + res.stderr
    out = _outputs(env)
    assert out["benchmark-entries"] == "0"  # outputs and report are still written
    summary = Path(env["GITHUB_STEP_SUMMARY"]).read_text()
    assert "No valid trials" in summary
    assert "infra_error" in summary


def test_benchmark_step_needs_entries() -> None:
    [bench] = [
        s for s in _action()["runs"]["steps"] if "github-action-benchmark@" in s.get("uses", "")
    ]
    assert "steps.run.outputs.benchmark-entries != '0'" in bench["if"]
