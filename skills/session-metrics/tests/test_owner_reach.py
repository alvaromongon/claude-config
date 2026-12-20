import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "TestDoubles"))
sys.path.insert(0, str(HERE.parent / "scripts"))

import owner_reach as reach  # noqa: E402
from github import FakeGh  # noqa: E402


def pr(number, created, merged=None, body="", ref="feature", user_type="User"):
    return {"number": number, "created_at": created, "merged_at": merged, "body": body,
            "head": {"ref": ref}, "user": {"type": user_type}}


def label(name, at):
    return {"event": "labeled", "created_at": at, "label": {"name": name}}


def search_item(number, created, closed=None, user_type="User"):
    return {"number": number, "created_at": created, "closed_at": closed, "user": {"type": user_type}}


R = "repos/o/r"


class LinkedIssueTests(unittest.TestCase):
    def test_reads_the_issue_a_pr_closes_from_its_body_else_from_its_branch_name(self):
        self.assertEqual(reach.linked_issue(pr(1, "", body="Closes #215.\n\nWhy…")), 215)
        self.assertEqual(reach.linked_issue(pr(1, "", body="fixes #7", ref="issue-9-x")), 7)
        self.assertEqual(reach.linked_issue(pr(1, "", ref="issue-134-cas-state-writes")), 134)
        self.assertIsNone(reach.linked_issue(pr(1, "", ref="docs/flows-document")))


class EscalationTests(unittest.TestCase):
    OPENED, MERGED = "2026-11-10T10:00:00Z", "2026-11-12T10:00:00Z"

    def escalated(self, *events):
        return reach.escalated(list(events), self.OPENED, self.MERGED)

    def test_a_ready_for_human_label_added_while_the_pr_was_open_is_an_escalation(self):
        self.assertTrue(self.escalated(label("ready-for-human", "2026-11-10T11:48:00Z")))

    def test_a_label_from_before_the_pr_existed_or_after_its_merge_is_not(self):
        self.assertFalse(self.escalated(label("ready-for-human", "2026-11-05T12:40:00Z"),
                                        label("ready-for-human", "2026-11-13T09:00:00Z")))

    def test_other_labels_and_removals_are_not(self):
        removal = {"event": "unlabeled", "created_at": "2026-11-11T00:00:00Z",
                   "label": {"name": "ready-for-human"}}
        self.assertFalse(self.escalated(label("storage", "2026-11-11T00:00:00Z"), removal))


class OwnerReachTests(unittest.TestCase):
    def routes(self, **extra):
        return {
            # 7: escalated through its issue; 8: clean queue merge; 9: escalated label on the PR itself
            f"{R}/pulls/7": pr(7, "2026-11-10T10:00:00Z", "2026-11-12T08:00:00Z", body="Closes #70"),
            f"{R}/issues/7/timeline": [],
            f"{R}/issues/70/timeline": [label("ready-for-agent", "2026-11-09T00:00:00Z"),
                                        label("ready-for-human", "2026-11-10T11:48:00Z")],
            f"{R}/pulls/8": pr(8, "2026-11-10T12:00:00Z", "2026-11-10T12:30:00Z", body="Closes #80"),
            f"{R}/issues/8/timeline": [],
            f"{R}/issues/80/timeline": [label("ready-for-agent", "2026-11-09T00:00:00Z")],
            f"{R}/pulls/9": pr(9, "2026-11-11T09:00:00Z", "2026-11-11T10:00:00Z", ref="docs/x"),
            f"{R}/issues/9/timeline": [label("ready-for-human", "2026-11-11T09:30:00Z")],
            "search/issues": [("is:pr created:", [
                search_item(7, "2026-11-10T10:00:00Z", "2026-11-12T08:00:00Z"),
                search_item(20, "2026-11-13T09:00:00Z"),                              # still open at the end
                search_item(21, "2026-11-13T10:00:00Z", "2026-11-20T10:00:00Z"),      # merged after the end
                search_item(22, "2026-11-13T11:00:00Z", "2026-11-13T12:00:00Z"),      # closed inside the window
                search_item(23, "2026-11-13T12:00:00Z", user_type="Bot"),             # Dependabot
            ])],
            **extra,
        }

    def measure(self, gh=None, merged=(7, 8, 9)):
        gh = gh or FakeGh(self.routes())
        return reach.owner_reach("o/r", "2026-11-09", "2026-11-15", list(merged), run=gh), gh

    def test_counts_escalated_merged_prs_and_prs_left_open_at_the_window_end(self):
        result, _ = self.measure()

        self.assertEqual(result["escalated"], [7, 9])
        self.assertEqual(result["left_open"], [20, 21])
        self.assertEqual(result["reached"], [7, 9, 20, 21])
        self.assertEqual(result["per_merged_pr"], 4 / 3)

    def test_without_an_end_date_a_pr_is_left_open_only_if_it_is_open_now(self):
        gh = FakeGh(self.routes())

        result = reach.owner_reach("o/r", "2026-11-09", None, [7, 8, 9], run=gh)

        self.assertEqual(result["left_open"], [20])

    def test_reads_only_through_gh_api_get_requests(self):
        _, gh = self.measure()

        self.assertTrue(all(call[:2] == ["gh", "api"] for call in gh.calls))
        self.assertTrue(all(call[call.index("-X") + 1] == "GET" for call in gh.calls if "-X" in call))

    def test_no_merged_prs_gives_no_ratio(self):
        result, _ = self.measure(merged=())

        self.assertIsNone(result["per_merged_pr"])


if __name__ == "__main__":
    unittest.main()
