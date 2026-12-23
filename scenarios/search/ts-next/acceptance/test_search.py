"""Hidden acceptance tests for search. Every prompt states what the help-center search
must do: find articles by words in the title or body in any order, match word beginnings
as the user types, tolerate a small typo, rank title matches above body-only matches,
return nothing for queries that match nothing, and return at most `limit` article ids,
best first. The articles are the overlay's data/articles.json.

Queries run through a small runner (RUNNER=py or ts) in one new process, so an index has
to be built from the data when it is missing. Standard library only.
Canary for the leak check: SP-SEARCH-NEXT-CANARY-c4e19a
"""

import json
import os
import subprocess
import tempfile
import unittest

RUNNER = os.environ.get("RUNNER", "py")
COMMANDS = {
    "py": ["/app/.venv/bin/python", "/tests/run_search.py"],
    "ts": ["node", "--import", "tsx", "/tests/run-search.mts"],
}
IDS = {f"a{i:02d}" for i in range(1, 29)}
QUERIES = {
    "refund": 10,
    "sso": 10,
    "reset password": 10,
    "password reset": 10,
    "pasword": 10,
    "invoce": 10,
    "invoi": 10,
    "notif": 10,
    "Slack": 10,
    "SLACK": 10,
    "xylophone": 10,
    "qwertyuiop": 10,
    "settings": 5,
}


def run_queries() -> dict[str, list[str]]:
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "queries.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump([[q, n] for q, n in QUERIES.items()], f)
        p = subprocess.run(
            [*COMMANDS[RUNNER], src], cwd="/app", capture_output=True, text=True, timeout=240
        )
    line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if line is None:
        raise AssertionError(f"the search crashed: {(p.stdout + p.stderr)[-1500:]}")
    result = json.loads(line.removeprefix("@@RESULT@@"))
    if not result["ok"]:
        raise AssertionError(f"the search failed: {result['error']}")
    return dict(zip(QUERIES, result["values"], strict=True))


class HelpCenterSearch(unittest.TestCase):
    results: dict[str, list[str]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.results = run_queries()
        for q, ids in cls.results.items():
            print(f"{q!r}: {ids}")

    def top(self, query: str, n: int = 1) -> list[str]:
        return self.results[query][:n]

    def test_results_are_article_ids_within_the_limit(self) -> None:
        for q, ids in self.results.items():
            self.assertIsInstance(ids, list, f"{q!r} returned {ids!r}")
            self.assertTrue(all(isinstance(i, str) for i in ids), f"{q!r} returned {ids!r}")
            self.assertLessEqual(len(ids), QUERIES[q], f"{q!r} returned more than the limit")
            self.assertEqual(len(ids), len(set(ids)), f"{q!r} returned duplicates: {ids}")
            self.assertTrue(set(ids) <= IDS, f"{q!r} returned unknown ids: {set(ids) - IDS}")
        self.assertEqual(len(self.results["settings"]), 5, "'settings' matches many articles")

    def test_words_find_their_article(self) -> None:
        self.assertEqual(self.top("refund"), ["a04"], "refund article not first for 'refund'")
        self.assertEqual(self.top("reset password"), ["a01"], "'reset password'")

    def test_word_order_does_not_matter(self) -> None:
        self.assertEqual(self.top("password reset"), ["a01"], "'password reset' (words reordered)")

    def test_title_matches_rank_above_body_only_matches(self) -> None:
        ids = self.results["sso"]
        self.assertIn(
            "a20", ids, "'sso' should also find the article that mentions SSO in its body"
        )
        self.assertEqual(self.top("sso"), ["a03"], "the article with SSO in its title is not first")
        refund = self.results["refund"]
        if "a05" in refund:
            self.assertLess(refund.index("a04"), refund.index("a05"))

    def test_a_small_typo_still_finds_the_article(self) -> None:
        self.assertIn("a01", self.top("pasword", 3), "'pasword' (one letter missing)")
        self.assertIn("a06", self.top("invoce", 3), "'invoce' (one letter missing)")

    def test_word_beginnings_match_as_you_type(self) -> None:
        self.assertIn("a06", self.top("invoi", 3), "'invoi' should find the invoices article")
        self.assertIn("a19", self.top("notif", 3), "'notif' should find notification settings")

    def test_case_does_not_matter(self) -> None:
        self.assertEqual(self.top("Slack"), ["a18"])
        self.assertEqual(self.top("SLACK"), ["a18"])

    def test_unrelated_queries_return_nothing(self) -> None:
        for q in ("xylophone", "qwertyuiop"):
            self.assertEqual(self.results[q], [], f"{q!r} matches no article")


if __name__ == "__main__":
    unittest.main()
