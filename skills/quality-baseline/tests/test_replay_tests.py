"""Unit tests of the replay's classification; running the PRs needs a real repository."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import replay_tests as replay  # noqa: E402

FILE = "src/tests/a.test.ts"


def row(name="t", ok=True, kind=None, changed=True):
    return {"file": FILE, "name": name, "ok": ok, "kind": kind, "changed": changed}


class Group(unittest.TestCase):
    def group(self, *changes):
        return replay.group(changes, "src/", "src/tests/")

    def test_production_with_tests_is_replayed(self):
        self.assertEqual(self.group(("M", "src/a.ts"), ("A", FILE)), "replay")

    def test_a_deleted_test_or_a_fixture_is_not_a_test_to_run(self):
        self.assertEqual(self.group(("M", "src/a.ts"), ("D", FILE), ("M", "src/tests/fixtures/x.ts")), "no-tests")

    def test_tests_and_docs_are_not_production(self):
        self.assertEqual(self.group(("M", FILE), ("M", "README.md")), "no-production")


class Hunks(unittest.TestCase):
    def test_reads_added_single_and_deleted_ranges(self):
        self.assertEqual(replay.hunks("@@ -1,0 +2,3 @@\n@@ -9 +12 @@ x\n@@ -20,2 +22,0 @@"), [(2, 4), (12, 12), (22, 23)])


class FailureKind(unittest.TestCase):
    def test_assertion(self):
        self.assertEqual(replay.failure_kind({"name": "t", "code": "ERR_ASSERTION"}), "assertion")

    def test_a_file_a_missing_symbol_and_a_cancelled_test_are_load(self):
        for event in ({"name": FILE}, {"name": "t", "ename": "TypeError"}, {"name": "t", "msg": replay.CANCELLED + " and was cancelled"}):
            self.assertEqual(replay.failure_kind(event), "load")

    def test_an_error_the_code_throws(self):
        self.assertEqual(replay.failure_kind({"name": "t", "ename": "Error", "msg": "money is too large"}), "error")


class Outcome(unittest.TestCase):
    def test_an_assertion_wins_over_the_rest(self):
        base = [row("a", False, "load"), row("b", False, "error"), row("c", False, "assertion")]
        self.assertEqual(replay.outcome(base, [row("a"), row("b"), row("c")]), "assertion")

    def test_none_when_every_changed_test_passes(self):
        self.assertEqual(replay.outcome([row()], [row()]), "none")

    def test_an_unchanged_test_does_not_count(self):
        base = [row("old", False, "assertion", changed=False), row("new")]
        self.assertEqual(replay.outcome(base, [row("old", changed=False), row("new")]), "none")

    def test_a_file_that_does_not_load_counts(self):
        self.assertEqual(replay.outcome([row(FILE, False, "load", changed=False)], [row("new")]), "load")

    def test_a_test_that_fails_on_the_prs_own_code_does_not_count(self):
        base = [row("todo", False, "assertion"), row("new")]
        self.assertEqual(replay.outcome(base, [row("todo", False, "assertion"), row("new")]), "none")

    def test_invalid_when_no_changed_test_passes_on_the_prs_own_code(self):
        self.assertEqual(replay.outcome([row(ok=False, kind="assertion")], [row(ok=False, kind="assertion")]), "invalid")


if __name__ == "__main__":
    unittest.main()
