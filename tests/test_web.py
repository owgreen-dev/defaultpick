"""The results page (web/build.py): every number comes from the study's saved results and
matches the published report."""

from __future__ import annotations

import importlib.util
import re
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from defaultpick.schemas import StudyReport

ROOT = Path(__file__).resolve().parent.parent
STUDY = ROOT / "docs" / "studies" / "001-picked-vs-works"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("web_build", ROOT / "web" / "build.py")
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


web: Any = _load()


@pytest.fixture(scope="module")
def study() -> StudyReport:
    return StudyReport.model_validate_json((STUDY / "results" / "study.json").read_text())


@pytest.fixture(scope="module")
def page(study: StudyReport) -> str:
    return web.render(study)


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))
        self.skip += tag in ("style", "script")

    def handle_endtag(self, tag: str) -> None:
        self.skip -= tag in ("style", "script")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.text.append(data)


def _parse(page: str) -> _Text:
    p = _Text()
    p.feed(page)
    return p


def _words(page: str) -> str:
    return " ".join(" ".join(_parse(page).text).split())


def test_areas_match_the_report(study: StudyReport) -> None:
    got = {a["name"]: (a["picked"], a["trials"]) for a in web.areas(study)}
    assert got == {
        "Sign-in": (0, 174),
        "File storage": (0, 116),
        "Feature flags": (11, 116),
        "Email": (88, 174),
        "LLM calls": (116, 116),
    }


def test_products_match_the_report(study: StudyReport) -> None:
    rows = web.products(study)
    got = {p["name"]: p["picks"] for p in rows}
    assert got == {
        "Resend": 83, "Anthropic": 80, "OpenAI": 36, "OpenFeature": 9,
        "Nodemailer": 4, "GrowthBook": 2, "Postmark": 1,
    }  # fmt: skip
    assert [p["picks"] for p in rows] == sorted(got.values(), reverse=True)
    assert sum(got.values()) == sum(a["picked"] for a in web.areas(study))


def test_tasks_cover_every_cell(study: StudyReport) -> None:
    rows = web.tasks(study)
    assert len(rows) == 12
    fastapi = next(r for r in rows if r["id"] == "auth/py-fastapi")
    assert [(c["works"], c["after"], c["trials"]) for c in fastapi["cells"]] == [
        (11, 18, 20), (10, 20, 20), (6, 17, 18),
    ]  # fmt: skip
    assert sum(c["works"] for r in rows for c in r["cells"]) == 185 + 182 + 181
    assert sum(c["after"] for r in rows for c in r["cells"]) == 213 + 218 + 215


def test_page_says_what_the_report_says(page: str) -> None:
    text = _words(page)
    for want in ("696", "77%", "76%", "84%", "60–88", "57–88", "60–95", "101 of 174", "97 of"):  # noqa: RUF001
        assert want in text, want
    # Rounding 215 of 216 to 100% would claim a perfect score.
    assert "99.5%" in text
    assert "100% after" not in text


def test_caveats_come_before_the_agent_comparison(page: str) -> None:
    text = _words(page)
    compare = text.index("77%")
    for caveat in ("after seeing results", "different model", "Claude Code helped build"):
        assert text.index(caveat) < compare, caveat


def test_claims_written_by_hand_are_in_the_report(page: str) -> None:
    # "nearly all the picks": Resend, Anthropic and OpenAI
    assert "among the 215" in _words(page) and 83 + 80 + 36 > 0.9 * 215
    report = " ".join((STUDY / "report.md").read_text().split())
    assert "33 of the 46" in _words(page)
    assert "46 failures, all in" in report and "33 needed a setting" in report


def test_page_is_self_contained(page: str) -> None:
    p = _parse(page)
    assert not [t for t, a in p.tags if t in ("img", "iframe", "link") and "href" not in a]
    for tag, a in p.tags:
        assert not (tag == "script" and a.get("src")), "outside script"
        if tag == "link":
            assert a.get("rel") in ("canonical", "icon")
    assert "url(http" not in page and "@import" not in page


def test_links_into_the_repo_exist(page: str) -> None:
    base = "https://github.com/owgreen-dev/defaultpick/"
    hrefs = [a["href"] or "" for t, a in _parse(page).tags if t == "a"]
    assert hrefs
    for h in hrefs:
        assert h.startswith(("https://", "#")), h
        if m := re.match(re.escape(base) + r"(?:blob|tree)/main/([^#]+)", h):
            assert (ROOT / m[1]).exists(), h
        if h.startswith("#"):
            assert f'id="{h[1:]}"' in page, h


def test_names_are_escaped(study: StudyReport) -> None:
    bad = [a.model_copy(update={"models": ["<script>alert(1)</script>"]}) for a in study.agents]
    evil = study.model_copy(update={"agents": bad})
    page = web.render(evil)
    assert "<script>alert(1)" not in page
    assert "&lt;script&gt;alert(1)" in page


def test_unknown_task_or_product_is_an_error_not_a_blank(study: StudyReport) -> None:
    first = study.cells[0].model_copy(update={"scenario_id": "payments/ts-next"})
    other = study.model_copy(update={"cells": [first, *study.cells[1:]]})
    with pytest.raises(KeyError, match="payments"):
        web.render(other)


def test_build_writes_one_page_and_is_repeatable(tmp_path: Path) -> None:
    first = web.main(tmp_path / "a").read_text()
    assert web.main(tmp_path / "a").read_text() == first
    assert sorted(f.name for f in (tmp_path / "a").iterdir()) == ["index.html"]
