"""Unit tests of the mutation comparison; running the PRs needs a real repository."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mutate_tests as mutate  # noqa: E402


def rows(group, *prs):
    """One PR per (caught, total)."""
    return [{"pr": f"{group}{i}", "group": group, "caught": str(int(n < caught)), "caught_by_suite": ""}
            for i, (caught, total) in enumerate(prs) for n in range(total)]


class ChangedLines(unittest.TestCase):
    def test_reads_each_file_and_skips_pure_deletions(self):
        diff = "+++ b/src/a.ts\n@@ -1 +1,2 @@\n@@ -9,2 +10,0 @@\n+++ b/src/b.ts\n@@ -3 +4 @@ x\n"
        self.assertEqual(mutate.changed_lines(diff), {"src/a.ts": [1, 2], "src/b.ts": [4]})


class Apply(unittest.TestCase):
    def test_positions_count_utf16_units(self):
        self.assertEqual(mutate.apply('"😀"; a.some(f)', {"start": 8, "end": 12, "text": "every"}), '"😀"; a.every(f)')


class Summary(unittest.TestCase):
    caught = staticmethod(lambda r: r["caught"] == "1")

    def test_counts_errors_and_leaves_unclear_prs_out(self):
        data = rows("test-first", (9, 10), (8, 10)) + rows("code-first", (5, 10), (6, 10)) + rows("unclear", (0, 10))
        s = mutate.summary(data, self.caught, rounds=200)
        self.assertEqual((s["test-first"]["caught"], s["test-first"]["errors"], s["code-first"]["share"]), (17, 20, 0.55))

    def test_small_prs_count_in_the_share_but_not_in_the_permutation(self):
        data = rows("test-first", (9, 10), (1, 1)) + rows("code-first", (5, 10), (6, 10))
        s = mutate.summary(data, self.caught, rounds=200)
        self.assertEqual((s["test-first"]["prs"], s["gap"]["compared"]), (2, [1, 2]))

    def test_equal_groups_show_no_difference(self):
        data = rows("test-first", *[(8, 10)] * 5) + rows("code-first", *[(8, 10)] * 5)
        self.assertEqual(mutate.summary(data, self.caught, rounds=200)["gap"]["p"], 1.0)


if __name__ == "__main__":
    unittest.main()
