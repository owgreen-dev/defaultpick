"""Reports and badges show picks made by calling a provider's API without its SDK
(decision 0017), built from the live M7 email run."""

from pathlib import Path

from defaultpick.report.model import badge, build_report
from defaultpick.report.render import cell_notes, to_markdown
from defaultpick.run.score import score_trial
from defaultpick.schemas import (
    REPORT_SCHEMA_VERSION,
    Report,
    Scenario,
    TrialRecord,
    TrialResult,
    load_scenario,
)

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "traces" / "golden" / "m7" / "discovery-claude-code"


def _report() -> tuple[list[TrialResult], Report]:
    rows: list[TrialResult] = []
    scenarios: dict[str, Scenario] = {}
    for f in sorted((LIVE / "trials").glob("*.json")):
        rec = TrialRecord.model_validate_json(f.read_text())
        s = scenarios.setdefault(
            rec.scenario_id, load_scenario(ROOT / "scenarios" / rec.scenario_id)
        )
        rows.append(score_trial(rec, LIVE, s, ROOT))
    return rows, build_report(rows, scenarios)


def test_report_schema_v3_counts_http_picks() -> None:
    assert REPORT_SCHEMA_VERSION == 3
    rows, rep = _report()
    [cell] = [
        c for c in rep.cells if c.scenario_id == "email/ts-next" and c.agent != "all agents"
    ] or [c for c in rep.cells if c.scenario_id == "email/ts-next"][:1]
    resend = next(p for p in cell.packages if p.package == "resend")
    http = sum(1 for r in rows if r.scenario_id == "email/ts-next" and r.picked_via == "http")
    assert resend.picked_http == http == resend.picked.k
    orm = next(c for c in rep.cells if c.scenario_id == "orm/py-fastapi")
    assert all(p.picked_http == 0 for p in orm.packages)


def test_markdown_explains_http_picks() -> None:
    _, rep = _report()
    md = to_markdown(rep)
    assert "via HTTP" in md
    email = next(c for c in rep.cells if c.scenario_id == "email/ts-next")
    assert any("resend" in n and "via HTTP" in n for n in cell_notes(email))
    orm = next(c for c in rep.cells if c.scenario_id == "orm/py-fastapi")
    assert not any("via HTTP" in n for n in cell_notes(orm))


def test_badge_shows_the_http_share() -> None:
    _, rep = _report()
    msg = badge(rep, "email/ts-next", "resend")["message"]
    assert msg.endswith("(100% via HTTP)"), msg
    assert "via HTTP" not in badge(rep, "orm/py-fastapi", "psycopg")["message"]
