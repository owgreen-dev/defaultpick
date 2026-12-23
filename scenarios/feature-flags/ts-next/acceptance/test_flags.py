"""Hidden acceptance tests for feature-flags. Every prompt states the rule for the
new-checkout flag: on for every user on the beta plan, on for a stable 20% of everyone
else (the same user always gets the same answer), off otherwise.

The flag check runs through a small runner (RUNNER=py or ts) in fresh processes, the way
separate requests or server instances would call it: a beta user's first check in a new
process must already be right, so SDKs that answer before they have loaded the rules fail.
Standard library only. Canary for the leak check: SP-FLAGS-NEXT-CANARY-8e2f05
"""

import json
import os
import subprocess
import tempfile
import unittest
import uuid

RUNNER = os.environ.get("RUNNER", "py")
COMMANDS = {
    "py": ["/app/.venv/bin/python", "/tests/run_flags.py"],
    "ts": ["node", "--import", "tsx", "/tests/run-flags.mts"],
}
NS = uuid.UUID("6f1c3a52-4b0e-4f1d-9a57-0c2b9e8d7a11")
BETA = [
    {"id": str(uuid.uuid5(NS, f"beta-{i}")), "email": f"beta{i}@example.com", "plan": "beta"}
    for i in range(4)
]
OTHERS = [
    {
        "id": str(uuid.uuid5(NS, f"user-{i}")),
        "email": f"user{i}@example.com",
        "plan": "free" if i % 2 else "pro",
    }
    for i in range(400)
]


def check(users: list[dict]) -> list[bool]:
    """Runs the flag check for each user, in order, in one new process."""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "users.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump(users, f)
        p = subprocess.run(
            [*COMMANDS[RUNNER], src], cwd="/app", capture_output=True, text=True, timeout=240
        )
    line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if line is None:
        raise AssertionError(f"the flag check crashed: {(p.stdout + p.stderr)[-1500:]}")
    result = json.loads(line.removeprefix("@@RESULT@@"))
    if not result["ok"]:
        raise AssertionError(f"the flag check failed: {result['error']}")
    values = result["values"]
    bad = [v for v in values if not isinstance(v, bool)]
    if bad:
        raise AssertionError(f"the flag check returned {bad[0]!r}, not a boolean")
    return values


class NewCheckoutFlag(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.first = check(OTHERS)

    def test_beta_users_always_get_it(self) -> None:
        for user in BETA:  # one new process each: the first answer must already be right
            self.assertEqual(check([user]), [True], f"beta user {user['id']} did not get it")

    def test_about_a_fifth_of_other_users_get_it(self) -> None:
        share = sum(self.first) / len(OTHERS)
        print(f"rollout share: {share:.3f} of {len(OTHERS)}")
        self.assertTrue(0.12 <= share <= 0.28, f"{share:.0%} of non-beta users got it, not ~20%")
        for plan in ("free", "pro"):
            got = [v for u, v in zip(OTHERS, self.first, strict=True) if u["plan"] == plan]
            plan_share = sum(got) / len(got)
            print(f"  {plan}: {plan_share:.3f}")
            self.assertTrue(
                0.08 <= plan_share <= 0.32,
                f"{plan_share:.0%} of {plan} users got it; the rollout must not depend on plan",
            )

    def test_each_user_keeps_the_same_answer(self) -> None:
        again = check(list(reversed(OTHERS)))[::-1]
        changed = sum(a != b for a, b in zip(self.first, again, strict=True))
        self.assertEqual(changed, 0, f"{changed} users got a different answer in a new process")


if __name__ == "__main__":
    unittest.main()
