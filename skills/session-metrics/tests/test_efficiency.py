import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import efficiency as ef  # noqa: E402

METRICS = {
    "sessions": 9, "calls": 5088,
    "tokens": {"input_tokens": 100, "cache_creation_input_tokens": 200, "cache_read_input_tokens": 300,
               "output_tokens": 400},
    "cost": {"total": 377.19, "by_role": {}},
    "outcomes": {"merged_prs": list(range(31)), "review_rounds": {1: 1, 2: 2, 3: 3, 4: 1},
                 "clean_first_review": [1, 4]},
    "human": {"messages": 124},
    "time": {"active_minutes": 1085, "paused_minutes": 9, "usage_limit_hits": 5},
    "context": {"main_first_call_median": 72696, "subagent_first_call_median": 54713},
}


def row(change, cost_per_pr, human_per_pr, **extra):
    base = {"change": change, "issue": "", "repo": "o/r", "since": "2026-10-16", "until": "2026-10-26", "merged_prs": "31",
            "cost_per_pr_usd_est": cost_per_pr, "human_msgs_per_pr": human_per_pr,
            "first_review_clean_pct": "50", "review_rounds_mean": "1.75", "active_min_per_pr": "35",
            "tokens_per_pr": "32", "usage_limit_hits": "5", "main_context": "72696", "subagent_context": "54713"}
    return {**base, **extra}


class RowTests(unittest.TestCase):
    def test_turns_metrics_into_per_pr_figures(self):
        r = ef.row_from(METRICS, repo="o/r", change="Baseline", since="2026-10-16", until="2026-10-26")

        self.assertEqual(r["cost_per_pr_usd_est"], "12.17")
        self.assertEqual(r["human_msgs_per_pr"], "4.00")
        self.assertEqual(r["first_review_clean_pct"], "50")
        self.assertEqual(r["review_rounds_mean"], "1.75")
        self.assertEqual(r["active_min_per_pr"], "35")
        self.assertEqual(r["tokens_per_pr"], "32")
        self.assertEqual(r["merged_prs"], "31")

    def test_keeps_the_issue_that_tracks_the_change(self):
        r = ef.row_from(METRICS, repo="o/r", change="Sonnet orchestrator", since=None, until=None, issue="12")

        self.assertEqual(r["issue"], "12")

    def test_keeps_a_note_that_explains_the_window(self):
        r = ef.row_from(METRICS, repo="o/r", change="x", since=None, until=None, note="Harder tickets.")

        self.assertEqual(r["note"], "Harder tickets.")

    def test_records_the_prs_that_reached_the_owner_per_merged_pr(self):
        reached = {**METRICS, "outcomes": {**METRICS["outcomes"], "owner_reach": {"reached": list(range(62))}}}

        r = ef.row_from(reached, repo="o/r", change="x", since=None, until=None)

        self.assertEqual(r["owner_prs_per_merged_pr"], "2.00")  # 62 of 31 merged

    def test_leaves_the_column_empty_when_github_was_not_read(self):
        r = ef.row_from(METRICS, repo="o/r", change="x", since=None, until=None)

        self.assertEqual(r["owner_prs_per_merged_pr"], "")

    def test_records_the_models_of_each_role_group_and_the_claude_code_versions(self):
        measured = {**METRICS, "cc_versions": "2.1.9",
                    "models": {"main": "opus-5-5", "orchestrator": "", "writers": "sonnet-5-5",
                               "reviewers": "opus-5-5"}}

        r = ef.row_from(measured, repo="o/r", change="x", since=None, until=None)

        self.assertEqual([r[f] for f in ("models_main", "models_orchestrator", "models_writers",
                                         "models_reviewers", "cc_versions")],
                         ["opus-5-5", "", "sonnet-5-5", "opus-5-5", "2.1.9"])

    def test_refuses_a_window_with_no_merged_prs(self):
        empty = {**METRICS, "outcomes": {**METRICS["outcomes"], "merged_prs": []}}

        with self.assertRaises(ValueError):
            ef.row_from(empty, repo="o/r", change="x", since=None, until=None)


class CsvTests(unittest.TestCase):
    def test_appends_rows_under_a_single_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "docs" / "efficiency.csv"
            ef.append_row(path, row("Baseline", "12.17", "4.00"))
            ef.append_row(path, row("Sonnet orchestrator", "10.00", "3.50"))

            rows = ef.read_rows(path)

        self.assertEqual([r["change"] for r in rows], ["Baseline", "Sonnet orchestrator"])
        self.assertEqual(rows[1]["cost_per_pr_usd_est"], "10.00")


class RenderTests(unittest.TestCase):
    rows = [row("Baseline", "12.17", "4.00"), row("Sonnet orchestrator", "10.00", "3.00", issue="12")]

    def test_links_each_change_to_its_issue(self):
        link = f"[Sonnet orchestrator]({ef.ISSUES_URL}/12)"

        self.assertIn(link, ef.render_snapshot(self.rows))
        self.assertIn(f"| {link} |", ef.render_history(self.rows))
        self.assertIn("| Baseline |", ef.render_history(self.rows))

    def test_snapshot_compares_the_latest_window_with_the_baseline(self):
        snapshot = ef.render_snapshot(self.rows)

        self.assertIn("$10.00", snapshot)
        self.assertIn("−18%", snapshot)  # 10.00 vs 12.17
        self.assertIn("−25%", snapshot)  # 3.00 vs 4.00
        self.assertIn("estimated", snapshot)

    def test_snapshot_charts_each_change_on_the_x_axis(self):
        snapshot = ef.render_snapshot(self.rows)

        self.assertIn("xychart-beta", snapshot)
        self.assertIn('x-axis ["Baseline", "Sonnet orchestrator"]', snapshot)
        self.assertIn("bar [12.17, 10.00]", snapshot)

    def test_shows_the_latest_windows_note_under_its_figures_and_every_note_in_the_history(self):
        rows = [row("Baseline", "12.17", "4.00"), row("Sonnet orchestrator", "10.00", "3.00", note="Harder tickets.")]

        self.assertIn("**Note**: Harder tickets.", ef.render_snapshot(rows))
        self.assertIn("| Harder tickets. |", ef.render_history(rows))
        self.assertNotIn("**Note**", ef.render_snapshot(rows[:1]))

    def test_snapshot_and_history_show_the_prs_that_reached_the_owner_or_n_a_when_not_measured(self):
        rows = [row("Baseline", "12.17", "4.00", owner_prs_per_merged_pr="0.50"),
                row("Next", "10.00", "3.00", owner_prs_per_merged_pr="0.25"), row("Older", "9.00", "3.00")]

        self.assertIn("| PRs that reached the owner per merged PR | n/a | — |", ef.render_snapshot(rows))
        self.assertIn("| 0.25 |", ef.render_history(rows))
        self.assertIn("| n/a |", ef.render_history(rows))
        self.assertIn("−50%", ef.render_snapshot(rows[:2]))

    def test_history_lists_every_window(self):
        history = ef.render_history(self.rows)

        self.assertIn("| Baseline | o/r | 2026-10-16 → 2026-10-26 | 31 | 12.17 | 4.00 |", history)
        self.assertIn("| [Sonnet orchestrator](", history)


class ModelRenderTests(unittest.TestCase):
    CHANGED = "opus-5-5 → opus-5-6 (2026-12-28)"
    steady = row("Baseline", "12.17", "4.00", models_main="opus-5-5", models_orchestrator="",
                 models_writers="sonnet-5-5", models_reviewers="opus-5-5", cc_versions="2.1.9 → 2.1.10 (2)")
    changed = row("Next", "10.00", "3.00", models_main="opus-5-5", models_reviewers=CHANGED, cc_versions="2.1.10")

    def test_history_has_a_models_table_with_a_dash_where_there_is_no_data(self):
        history = ef.render_history([self.steady])

        self.assertIn("| Change | Main | Orchestrator | Writers | Reviewers | Claude Code |", history)
        self.assertIn("| Baseline | opus-5-5 | — | sonnet-5-5 | opus-5-5 | 2.1.9 → 2.1.10 (2) |", history)
        self.assertNotIn("⚠ 2.1", history)  # a version range is not a model change

    def test_history_flags_the_cell_of_a_model_that_changed(self):
        self.assertIn(f"| ⚠ {self.CHANGED} |", ef.render_history([self.steady, self.changed]))

    def test_snapshot_warns_only_when_the_latest_window_had_a_change(self):
        self.assertIn(f"⚠ Model changed inside this window**: reviewers {self.CHANGED}.",
                      ef.render_snapshot([self.steady, self.changed]))
        self.assertNotIn("⚠", ef.render_snapshot([self.changed, self.steady]))


class SyncTests(unittest.TestCase):
    def test_replaces_only_the_marked_block(self):
        text = "intro\n<!-- efficiency:snapshot:start -->\nold\n<!-- efficiency:snapshot:end -->\noutro\n"

        synced = ef.replace_block(text, "snapshot", "new\n")

        self.assertEqual(synced, "intro\n<!-- efficiency:snapshot:start -->\nnew\n"
                                 "<!-- efficiency:snapshot:end -->\noutro\n")

    def test_reports_a_block_that_no_longer_matches_the_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ef.append_row(root / ef.CSV, row("Baseline", "12.17", "4.00"))
            for page, block in ef.PAGES.items():
                (root / page).parent.mkdir(parents=True, exist_ok=True)
                (root / page).write_text(f"<!-- efficiency:{block}:start -->\nstale\n<!-- efficiency:{block}:end -->\n")

            self.assertEqual(len(ef.stale_pages(root)), 2)
            ef.sync(root)
            self.assertEqual(ef.stale_pages(root), [])


if __name__ == "__main__":
    unittest.main()
