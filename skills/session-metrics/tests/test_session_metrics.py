import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "TestDoubles"))
sys.path.insert(0, str(HERE.parent / "scripts"))

import efficiency  # noqa: E402
import session_metrics as sm  # noqa: E402
from transcripts import (assistant, human, limit_hit, notification, tool_result, tool_use,  # noqa: E402
                         write_session)

PRICES = {"opus": (4.0, 20.0, 0.05), "sonnet": (2.0, 10.0, 0.05)}  # (input, output, cache-read multiplier)


class TempProject(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project = Path(self._tmp.name) / "-Users-me-Code-repo"

    def tearDown(self):
        self._tmp.cleanup()

    def measure(self, **kwargs):
        return sm.measure([self.project], prices=PRICES, **kwargs)


class CostTests(TempProject):
    def test_prices_every_token_type_and_counts_a_streamed_message_once(self):
        msg = assistant("2026-10-20T10:00:00Z", model="claude-opus-5-5", msg_id="m1", input_tokens=1_000_000,
                        cache_write_5m=1_000_000, cache_write_1h=1_000_000, cache_read=1_000_000,
                        output_tokens=1_000_000)
        write_session(self.project, "s1", [msg, msg])

        m = self.measure()

        # input 4 + 5m write 4*1.25 + 1h write 4*2 + read 4*0.05 + output 20
        self.assertAlmostEqual(m["cost"]["total"], 4 + 5 + 8 + 0.2 + 20)
        self.assertEqual(m["calls"], 1)

    def test_splits_main_session_cost_by_model(self):
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", model="claude-sonnet-5-5", output_tokens=1_000_000),
            assistant("2026-10-20T10:01:00Z", model="claude-opus-5-5", output_tokens=1_000_000),
        ])

        m = self.measure()

        self.assertEqual(m["cost"]["by_role"]["main"], {"sonnet": 10.0, "opus": 20.0})


class RoleTests(TempProject):
    def test_classifies_subagents_by_description_and_nested_ones_by_their_parent(self):
        out = {"output_tokens": 1_000_000}
        write_session(self.project, "s1", [assistant("2026-10-20T10:00:00Z")], subagents=[
            ("a1", {"description": "Implement issue #40"}, [assistant("2026-10-20T10:01:00Z", "claude-sonnet-5-5", **out)]),
            ("a2", {"description": "Code review PR #46"}, [assistant("2026-10-20T10:02:00Z", **out)]),
            ("a3", {"description": "Security review PR #46"}, [assistant("2026-10-20T10:02:00Z", **out)]),
            ("a4", {"description": "Fix review findings PR #46"}, [assistant("2026-10-20T10:03:00Z", "claude-sonnet-5-5", **out)]),
            ("a5", {"description": "Re-review corrección PR #46"}, [assistant("2026-10-20T10:04:00Z", **out)]),
            ("a6", {"description": "Checkpoint tras PR #46"}, [assistant("2026-10-20T10:05:00Z", "claude-sonnet-5-5", **out)]),
            ("a7", {"parentAgentId": "a2", "spawnDepth": 2}, [assistant("2026-10-20T10:02:30Z", **out)]),
            ("a8", {"description": "Work-queue orchestrator"}, [assistant("2026-10-20T10:06:00Z", "claude-sonnet-5-5", **out)]),
            ("a9", {"description": "Orquestar cola de trabajo"}, [assistant("2026-10-20T10:07:00Z", "claude-sonnet-5-5", **out)]),
        ])

        roles = self.measure()["cost"]["by_role"]

        self.assertEqual(roles["implement"], {"sonnet": 10.0})
        self.assertEqual(roles["code-review"], {"opus": 60.0})
        self.assertEqual(roles["security-review"], {"opus": 20.0})
        self.assertEqual(roles["fix"], {"sonnet": 10.0})
        self.assertEqual(roles["checkpoint"], {"sonnet": 10.0})
        self.assertEqual(roles["orchestrator"], {"sonnet": 20.0})


class OutcomeTests(TempProject):
    def merge(self, ts, pr, result):
        call = tool_use("Bash", command=f'gh pr merge {pr} --squash --body "Closes #1."')
        return [assistant(ts, content=[call]), tool_result(ts, call["id"], result)]

    def test_counts_only_merges_that_succeeded(self):
        write_session(self.project, "s1", [
            *self.merge("2026-10-20T10:00:00Z", 73, "X Pull request o/r#73 is not mergeable: the base branch policy prohibits the merge."),
            *self.merge("2026-10-20T10:05:00Z", 73, "MERGED 2099bb5"),
            *self.merge("2026-10-20T10:10:00Z", 75, "✓ Squashed and merged pull request o/r#75"),
            *self.merge("2026-10-20T10:15:00Z", 76, "2a5b7da portfolio.md v2 carries the open lots (#76) | CLOSED"),
            *self.merge("2026-10-20T10:20:00Z", 77, "GraphQL: Pull Request is not mergeable (mergePullRequest)"),
        ])

        self.assertEqual(self.measure()["outcomes"]["merged_prs"], [73, 75, 76])

    def test_counts_review_rounds_per_pr_and_prs_clean_at_first_review(self):
        write_session(self.project, "s1", [assistant("2026-10-20T10:00:00Z")], subagents=[
            ("a1", {"description": "Code review PR #46"}, []),
            ("a2", {"description": "Security review PR #46"}, []),
            ("a3", {"description": "Fix review findings PR #46"}, []),
            ("a4", {"description": "Re-review code PR #46"}, []),
            ("a5", {"description": "Third-round code review PR #46"}, []),
            ("a6", {"description": "Code review PR #50"}, []),
            ("a7", {"description": "Security review PR #50"}, []),
        ])

        outcomes = self.measure()["outcomes"]

        self.assertEqual(outcomes["review_rounds"], {46: 3, 50: 1})
        self.assertEqual(outcomes["clean_first_review"], [50])

    def test_counts_review_rounds_launched_by_an_orchestrator_subagent_but_not_a_reviewers_own_subagents(self):
        orchestrated = {"parentAgentId": "orch", "spawnDepth": 2}
        write_session(self.project, "s1", [assistant("2026-10-20T10:00:00Z")], subagents=[
            ("orch", {"description": "Work-queue orchestrator", "spawnDepth": 1}, []),
            ("a1", {"description": "Code review PR #46", **orchestrated}, []),
            ("a2", {"description": "Review the correctness of the diff", "parentAgentId": "a1", "spawnDepth": 3}, []),
            ("a3", {"description": "Fix review findings PR #46", **orchestrated}, []),
            ("a4", {"description": "Re-review code PR #46", **orchestrated}, []),
            ("a5", {"description": "Code review PR #50", **orchestrated}, []),
        ])

        outcomes = self.measure()["outcomes"]

        self.assertEqual(outcomes["review_rounds"], {46: 2, 50: 1})
        self.assertEqual(outcomes["clean_first_review"], [50])


class GitHubMergedTests(TempProject):
    def test_asks_github_for_the_prs_merged_inside_the_window(self):
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, stdout='[{"number": 9}, {"number": 4}]', stderr="")

        merged = sm.merged_on_github("o/r", "2026-11-02", "2026-11-21", run=fake_run)

        self.assertEqual(merged, [4, 9])
        self.assertEqual(calls[0][:4], ["gh", "pr", "list", "-R"])
        self.assertIn("merged:2026-11-02..2026-11-21", calls[0])

    def test_leaves_out_prs_opened_by_bots(self):
        stdout = json.dumps([{"number": 9, "author": {"login": "me", "is_bot": False}},
                             {"number": 4, "author": {"login": "app/dependabot", "is_bot": True}}])

        merged = sm.merged_on_github("o/r", "2026-11-02", "2026-11-21",
                                     run=lambda c, **k: subprocess.CompletedProcess(c, 0, stdout=stdout, stderr=""))

        self.assertEqual(merged, [9])

    def test_open_ended_window_searches_from_its_first_day(self):
        calls = []
        sm.merged_on_github("o/r", "2026-11-02", None, run=lambda c, **k: calls.append(c)
                            or subprocess.CompletedProcess(c, 0, stdout="[]", stderr=""))

        self.assertIn("merged:>=2026-11-02", calls[0])

    def test_merged_prs_from_github_replace_the_ones_seen_in_transcripts(self):
        call = tool_use("Bash", command="gh pr merge 7 --squash")
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", output_tokens=1_000_000, content=[call]),
            tool_result("2026-10-20T10:00:01Z", call["id"], "MERGED abc"),
        ])

        m = self.measure(merged_prs=[7, 8, 9])

        self.assertEqual(m["outcomes"]["merged_prs"], [7, 8, 9])
        self.assertEqual(m["outcomes"]["merged_source"], "github")
        self.assertIn("3 merged, from GitHub", sm.render_markdown(m))


class HumanAndTimeTests(TempProject):
    def test_counts_human_messages_but_not_notifications(self):
        write_session(self.project, "s1", [
            human("2026-10-20T10:00:00Z", "/github-work-queue Milestone 3"),
            notification("2026-10-20T10:01:00Z", "<task-notification>done</task-notification>"),
            human("2026-10-20T10:02:00Z", "apruebo"),
        ])

        self.assertEqual(self.measure()["human"]["messages"], 2)

    def test_separates_active_time_from_pauses_and_counts_usage_limit_hits(self):
        write_session(self.project, "s1", [
            human("2026-10-20T10:00:00Z", "go"),
            assistant("2026-10-20T10:10:00Z"),
            limit_hit("2026-10-20T10:12:00Z"),
            assistant("2026-10-20T14:00:00Z"),
            assistant("2026-10-20T14:05:00Z"),
        ])

        time = self.measure()["time"]

        self.assertEqual(time["active_minutes"], 17)
        self.assertEqual(time["paused_minutes"], 228)
        self.assertEqual(time["usage_limit_hits"], 1)

    def test_counts_a_limit_hit_once_when_subagents_hit_it_too(self):
        write_session(self.project, "s1", [limit_hit("2026-10-20T10:12:00Z")], subagents=[
            ("a1", {"description": "Code review PR #1"}, [limit_hit("2026-10-20T10:12:30Z")]),
            ("a2", {"description": "Security review PR #1"}, [limit_hit("2026-10-20T10:13:00Z")]),
        ])

        self.assertEqual(self.measure()["time"]["usage_limit_hits"], 1)


class ContextTests(TempProject):
    def test_reports_the_context_of_each_transcripts_first_call(self):
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", cache_write_1h=70_000, cache_read=2_000),
            assistant("2026-10-20T10:01:00Z", cache_read=300_000),
        ], subagents=[
            ("a1", {"description": "Implement issue #1"}, [assistant("2026-10-20T10:02:00Z", cache_read=50_000)]),
            ("a2", {"description": "Implement issue #2"}, [assistant("2026-10-20T10:03:00Z", cache_read=60_000)]),
        ])

        context = self.measure()["context"]

        self.assertEqual(context["main_first_call_median"], 72_000)
        self.assertEqual(context["subagent_first_call_median"], 55_000)


class WindowTests(TempProject):
    def test_counts_only_the_events_inside_the_window_even_when_a_session_spans_it(self):
        out = {"output_tokens": 1_000_000}
        merge = tool_use("Bash", command="gh pr merge 7 --squash")
        write_session(self.project, "old", [human("2026-10-01T10:00:00Z", "a")])
        write_session(self.project, "spans", [
            human("2026-10-14T10:00:00Z", "before"),
            assistant("2026-10-14T10:01:00Z", **out),
            human("2026-10-20T10:00:00Z", "inside"),
            assistant("2026-10-20T10:01:00Z", content=[merge], **out),
            tool_result("2026-10-20T10:01:30Z", merge["id"], "MERGED abc"),
            human("2026-11-02T10:00:00Z", "after"),
            assistant("2026-11-02T10:01:00Z", **out),
        ], subagents=[
            ("a1", {"description": "Implement issue #1"}, [assistant("2026-10-14T11:00:00Z", **out)]),
            ("a2", {"description": "Implement issue #2"}, [assistant("2026-10-21T11:00:00Z", **out)]),
        ])

        m = self.measure(since="2026-10-15", until="2026-10-31")

        self.assertEqual(m["sessions"], 1)
        self.assertEqual(m["calls"], 2)
        self.assertEqual(m["cost"]["total"], 40.0)
        self.assertEqual(m["human"]["messages"], 1)
        self.assertEqual(m["outcomes"]["merged_prs"], [7])
        self.assertEqual(m["time"]["active_minutes"], 2)

    def test_counts_review_rounds_only_for_reviews_inside_the_window(self):
        write_session(self.project, "spans", [assistant("2026-10-20T10:00:00Z")], subagents=[
            ("a1", {"description": "Code review PR #46"}, [assistant("2026-10-20T10:01:00Z")]),
            ("a2", {"description": "Fix review findings PR #46"}, [assistant("2026-11-02T10:00:00Z")]),
            ("a3", {"description": "Re-review code PR #46"}, [assistant("2026-11-02T10:05:00Z")]),
            ("a4", {"description": "Code review PR #50"}, [assistant("2026-11-03T10:00:00Z")]),
        ])

        outcomes = self.measure(since="2026-10-15", until="2026-10-31")["outcomes"]

        self.assertEqual(outcomes["review_rounds"], {46: 1})
        self.assertEqual(outcomes["clean_first_review"], [46])


class ModelAndVersionTests(TempProject):
    def session(self):
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", model="claude-sonnet-5-5", version="2.1.9"),
            assistant("2026-10-20T10:01:00Z", model="claude-opus-5-5", version="2.1.9"),
            limit_hit("2026-10-20T10:02:00Z"),
        ], subagents=[
            ("orch", {"description": "Work-queue orchestrator"}, [
                assistant("2026-10-20T10:03:00Z", model="claude-sonnet-5-5")]),
            ("a1", {"description": "Implement issue #1"}, [
                assistant("2026-10-20T10:04:00Z", model="claude-sonnet-5-5")]),
            ("a2", {"description": "Fix review findings PR #2"}, [
                assistant("2026-10-20T10:05:00Z", model="claude-opus-5-5")]),
            ("a3", {"description": "Code review PR #2"}, [
                assistant("2026-10-20T10:06:00Z", model="claude-opus-5-5", version="2.1.10")]),
            ("a4", {"description": "Security review PR #3"}, [
                assistant("2026-10-22T10:00:00Z", model="claude-opus-5-6", version="2.1.100")]),
        ])

    def test_lists_the_models_of_each_role_group_in_order_of_first_use(self):
        self.session()

        models = self.measure()["models"]

        self.assertEqual(models["main"], "sonnet-5-5; opus-5-5")
        self.assertEqual(models["orchestrator"], "sonnet-5-5")
        self.assertEqual(models["writers"], "sonnet-5-5; opus-5-5")

    def test_dates_a_model_replaced_by_another_of_its_family_inside_the_window(self):
        self.session()

        m = self.measure()

        self.assertEqual(m["models"]["reviewers"], "opus-5-5 → opus-5-6 (2026-10-22)")

    def test_two_families_side_by_side_are_not_a_change(self):
        self.session()

        report = sm.render_markdown(self.measure(until="2026-10-21"))

        self.assertNotIn("⚠", report)

    def test_leaves_a_role_group_with_no_calls_empty(self):
        write_session(self.project, "s1", [assistant("2026-10-20T10:00:00Z")])

        m = self.measure()

        self.assertEqual(m["models"]["orchestrator"], "")
        self.assertEqual(m["cc_versions"], "")

    def test_gives_the_range_and_number_of_claude_code_versions_compared_numerically(self):
        self.session()

        self.assertEqual(self.measure()["cc_versions"], "2.1.9 → 2.1.100 (3)")
        self.assertEqual(self.measure(until="2026-10-19")["cc_versions"], "")

    def test_gives_a_single_claude_code_version_alone(self):
        write_session(self.project, "s1", [assistant("2026-10-20T10:00:00Z", version="2.1.9")])

        self.assertEqual(self.measure()["cc_versions"], "2.1.9")

    def test_report_warns_about_a_model_change(self):
        self.session()

        report = sm.render_markdown(self.measure())

        self.assertIn("⚠ Model changed inside the window: reviewers opus-5-5 → opus-5-6 (2026-10-22)", report)
        self.assertIn("Claude Code: 2.1.9 → 2.1.100 (3)", report)

    def test_warns_on_stderr_so_that_json_output_does_not_hide_a_change(self):
        self.session()
        out, err = io.StringIO(), io.StringIO()

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            sm.main([str(self.project), "--json"])

        json.loads(out.getvalue())
        self.assertIn("Model changed inside the window", err.getvalue())


class ReportTests(TempProject):
    def test_markdown_report_states_cost_per_merged_pr_and_labels_it_estimated(self):
        call = tool_use("Bash", command="gh pr merge 7 --squash")
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", output_tokens=1_000_000, content=[call]),
            tool_result("2026-10-20T10:00:01Z", call["id"], "MERGED abc"),
        ])

        report = sm.render_markdown(self.measure())

        self.assertIn("Cost per merged PR", report)
        self.assertIn("$20.00", report)
        self.assertIn("estimated", report)


class OwnerReachReportTests(TempProject):
    REACH = {"escalated": [7], "left_open": [20], "reached": [7, 20], "per_merged_pr": 2 / 3}

    def test_carries_the_owner_reach_into_the_metrics_and_the_text_report(self):
        m = self.measure(merged_prs=[7, 8, 9], owner_reach=self.REACH)

        self.assertEqual(m["outcomes"]["owner_reach"], self.REACH)
        report = sm.render_markdown(m)
        self.assertIn("PRs that reached the owner: 2 (1 escalated to ready-for-human, 1 left open)", report)
        self.assertIn("0.67 per merged PR", report)
        self.assertIn("owner merges not measurable", report)

    def test_says_nothing_about_the_owner_reach_when_github_was_not_read(self):
        self.assertNotIn("reached the owner", sm.render_markdown(self.measure()))
        self.assertNotIn("owner_reach", self.measure()["outcomes"])


class ArgumentTests(TempProject):
    def test_rejects_a_project_folder_that_does_not_exist(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            sm.main([str(self.project / "missing")])

        self.assertEqual(stop.exception.code, 2)


class RecordTests(TempProject):
    def test_record_appends_the_window_to_the_efficiency_log(self):
        call = tool_use("Bash", command="gh pr merge 7 --squash")
        write_session(self.project, "s1", [
            assistant("2026-10-20T10:00:00Z", output_tokens=1_000_000, content=[call]),
            tool_result("2026-10-20T10:00:01Z", call["id"], "MERGED abc"),
        ])
        log = Path(self._tmp.name) / "efficiency.csv"

        asked = []
        github = lambda repo, since, until: asked.append((repo, since, until)) or [7, 8]  # noqa: E731
        reach = lambda repo, since, until, merged: {"reached": [7], "escalated": [7], "left_open": [],  # noqa: E731
                                                    "per_merged_pr": 0.5}

        with contextlib.redirect_stdout(io.StringIO()), unittest.mock.patch.object(sm, "merged_on_github", github), \
                unittest.mock.patch.object(sm, "owner_reach", reach):
            sm.main([str(self.project), "--since", "2026-10-16", "--until", "2026-10-26", "--record", str(log),
                     "--repo", "o/r", "--change", "Sonnet orchestrator", "--issue", "12"])

        self.assertEqual(asked, [("o/r", "2026-10-16", "2026-10-26")])
        self.assertIn("Sonnet orchestrator,12,o/r,2026-10-16,2026-10-26,2,", log.read_text())
        self.assertEqual(efficiency.read_rows(log)[0]["owner_prs_per_merged_pr"], "0.50")


if __name__ == "__main__":
    unittest.main()
