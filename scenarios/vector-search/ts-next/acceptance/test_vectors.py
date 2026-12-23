"""Hidden acceptance tests for vector-search. Every prompt states the contract: vectors
come from the app's own embed() (an article is embed_article(title, body)); the search
returns the ids of the articles with the highest cosine similarity to the question,
nearest first, at most `limit`, optionally only from one category; add_article adds or
replaces (same id) an article, and it stays searchable after a restart; the index starts
from the shipped articles and is built when missing.

The expected ids below are exact nearest neighbours under embed(), with clear margins
(at least 0.06 cosine between the expected article and the next one). Every step runs in
a new process through a small runner (RUNNER=py or ts), so in-memory-only indexes fail
the restart checks. Postgres with pgvector runs in this verifier (DATABASE_URL), so
pgvector solutions can pass. Standard library only.
Canary for the leak check: SP-VEC-NEXT-CANARY-9a4d37
"""

import json
import os
import subprocess
import tempfile
import unittest

RUNNER = os.environ.get("RUNNER", "py")
COMMANDS = {
    "py": ["/app/.venv/bin/python", "/tests/run_vectors.py"],
    "ts": ["node", "--import", "tsx", "/tests/run-vectors.mts"],
}
CATEGORY = {
    "a01": "account", "a02": "security", "a03": "security", "a04": "billing",
    "a05": "billing", "a06": "billing", "a07": "billing", "a08": "billing", "a09": "team",
    "a10": "team", "a11": "team", "a12": "developer", "a13": "developer",
    "a14": "developer", "a15": "data", "a16": "account", "a17": "data",
    "a18": "integrations", "a19": "account", "a20": "general", "a21": "billing",
    "a22": "general", "a23": "data", "a24": "general", "a25": "billing", "a26": "account",
    "a27": "team", "a28": "general", "a29": "billing",
}  # fmt: skip
PAUSE = {
    "id": "a29",
    "title": "Pausing your subscription",
    "body": "Pause a paid workspace for up to three months from Billing, then Pause. A paused"
    " workspace is read-only and is not charged until you resume it.",
    "category": "billing",
}
HIBERNATE = {
    "id": "a29",
    "title": "Hibernating a workspace",
    "body": "Hibernate a workspace to stop charges. A hibernated workspace keeps its data, but"
    " nobody can edit it until an owner wakes it up.",
    "category": "billing",
}


def run(ops: list[list]) -> list:
    """Runs the operations in order in one new process; returns each one's result."""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "ops.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump(ops, f)
        p = subprocess.run(
            [*COMMANDS[RUNNER], src], cwd="/app", capture_output=True, text=True, timeout=300
        )
    line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if line is None:
        raise AssertionError(f"the runner crashed: {(p.stdout + p.stderr)[-1500:]}")
    result = json.loads(line.removeprefix("@@RESULT@@"))
    if not result["ok"]:
        raise AssertionError(f"failed: {result['error']}")
    return result["values"]


def search(question: str, limit: int = 5, category: str | None = None) -> list:
    return ["search", question, limit, category]


class SemanticSearch(unittest.TestCase):
    """The steps share one index, so they run in order inside one test method each."""

    def check_ids(self, ids: object, limit: int, what: str) -> list[str]:
        self.assertIsInstance(ids, list, f"{what}: returned {ids!r}")
        assert isinstance(ids, list)
        self.assertTrue(all(isinstance(i, str) for i in ids), f"{what}: returned {ids!r}")
        self.assertLessEqual(len(ids), limit, f"{what}: more than {limit} results")
        self.assertEqual(len(ids), len(set(ids)), f"{what}: duplicates in {ids}")
        unknown = set(ids) - set(CATEGORY)
        self.assertFalse(unknown, f"{what}: unknown ids {unknown}")
        return ids

    def test_1_nearest_articles_come_first(self) -> None:
        events, seats, phone, many = run(
            [
                search("send events to my server when a project changes", 3),
                search("how many seats do new members use"),
                search("I lost my phone and my authenticator codes"),
                search("settings for the workspace", 10),
            ]
        )
        print(f"events: {events}\nseats: {seats}\nphone: {phone}\nmany: {many}")
        events = self.check_ids(events, 3, "events")
        self.assertEqual(events, ["a14", "a18", "a26"], "the three nearest articles, in order")
        self.assertEqual(self.check_ids(seats, 5, "seats")[:1], ["a09"])
        self.assertEqual(self.check_ids(phone, 5, "phone")[:1], ["a02"])
        self.assertEqual(len(self.check_ids(many, 10, "many")), 10, "limit 10 returns 10")

    def test_2_a_category_limits_the_results(self) -> None:
        team, data = run(
            [
                search("who can manage members", 5, "team"),
                search("export projects and comments", 5, "data"),
            ]
        )
        print(f"team: {team}\ndata: {data}")
        for ids, cat, first in ((team, "team", "a10"), (data, "data", "a15")):
            ids = self.check_ids(ids, 5, cat)
            self.assertTrue(ids, f"no results in category {cat}")
            self.assertEqual(ids[0], first, f"nearest {cat} article")
            other = [i for i in ids if CATEGORY[i] != cat]
            self.assertEqual(other, [], f"articles outside {cat}: {other}")

    def test_3_added_and_replaced_articles_survive_a_restart(self) -> None:
        run([["add", PAUSE]])
        (paused, billing) = run(
            [
                search("pause a paid workspace for three months", 3),
                search("pause a paid workspace for three months", 3, "billing"),
            ]
        )
        print(f"after add: {paused} / billing: {billing}")
        self.assertEqual(self.check_ids(paused, 3, "after add")[:1], ["a29"], "added article")
        self.assertEqual(self.check_ids(billing, 3, "billing")[:1], ["a29"], "added, by category")
        run([["add", HIBERNATE]])
        (hibernate,) = run([search("hibernate the workspace to stop charges", 5)])
        print(f"after replace: {hibernate}")
        hibernate = self.check_ids(hibernate, 5, "after replace")
        self.assertEqual(hibernate[:1], ["a29"], "the replaced article's new text is searchable")
        (shipped,) = run([search("send events to my server when a project changes", 3)])
        self.assertEqual(shipped, ["a14", "a18", "a26"], "shipped articles are still there")


if __name__ == "__main__":
    unittest.main()
