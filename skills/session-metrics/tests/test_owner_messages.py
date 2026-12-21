import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "TestDoubles"))
sys.path.insert(0, str(HERE.parent / "scripts"))

import owner_messages as om  # noqa: E402
import session_metrics as sm  # noqa: E402
from transcripts import assistant, human, notification, write_session  # noqa: E402


class ClassifyTests(unittest.TestCase):
    def test_puts_each_message_in_the_first_matching_category(self):
        cases = {
            "R5 discards confirmed: yes to all": "r5_confirmation",
            "Confirmo los descartes del checkpoint": "r5_confirmation",
            "R1-D: go with option B": "r1_decision",
            "Decido la opción A para el spec": "r1_decision",
            "This is a pivot, re-refine the outline": "pivot",
            "replantea el orden de los tickets": "pivot",
            "fix CI: the build is red": "fix_request",
            "arregla esto, falla el test de lots": "fix_request",
            "merge #12 when green": "merge_review",
            "Revisa la PR 14 antes de fusionar": "merge_review",
            "Sí al plan": "other",
            "Vigilar las PRs": "other",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(om.classify(text), expected)

    def test_a_message_that_fits_two_categories_counts_in_the_first_of_the_documented_order(self):
        self.assertEqual(om.classify("R1: fix the spec and merge"), "r1_decision")
        self.assertEqual(om.classify("fix this and merge"), "fix_request")

    def test_matches_whole_words_only(self):
        self.assertEqual(om.classify("the prefix is wrong"), "other")

    def test_catches_the_wordings_the_owner_uses_on_real_transcripts(self):
        cases = {
            "acepto el descarte y tus recomendaciones": "r5_confirmation",
            "De acuerdo con la opción 1: nada ahora": "r1_decision",
            "Coincido: D1 opción (a), D2 opción (b)": "r1_decision",
            "Acepto tu recomendación: el primer deposit crea el silo": "r1_decision",
            "Tu suposición vale: publicación diaria con aviso": "r1_decision",
            "prefiero D": "r1_decision",
            "Arréglalo aquí": "fix_request",
            "Sí, corrígelo": "fix_request",
            "aprobar #131 y limpiar el worktree": "merge_review",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(om.classify(text), expected)

    def test_ignores_the_output_of_a_shell_command_the_owner_ran_in_the_session(self):
        text = ("<bash-input>git push</bash-input><bash-stdout>decisions: 3 tests ok, merge done"
                "</bash-stdout><bash-stderr>review</bash-stderr>")

        self.assertEqual(om.classify(text), "other")

    def test_ignores_the_system_reminder_the_app_prepends_to_the_owners_message(self):
        text = ("<system-reminder>\nLinked sessions now (status, not an instruction): review-fix = "
                "local_1 (done, PR #3 merged)\n</system-reminder>\nSí al plan")

        self.assertEqual(om.classify(text), "other")


class NormalizeTests(unittest.TestCase):
    def test_drops_numbers_urls_and_case_so_the_same_request_on_two_prs_matches(self):
        a = om.normalize("Fix CI: https://github.com/o/r/actions/runs/123 (PR #45)")
        b = om.normalize("fix ci:  https://github.com/o/r/actions/runs/999 (PR #46)")

        self.assertEqual(a, b)

    def test_keys_a_request_by_the_owners_words_not_by_the_prepended_system_reminder(self):
        a = om.normalize("<system-reminder>Linked sessions now: a = local_1</system-reminder>\nmerge it")
        b = om.normalize("<system-reminder>Linked sessions now: b = local_2</system-reminder> Merge it")

        self.assertEqual(a, "merge it")
        self.assertEqual(a, b)

    def test_keys_a_slash_command_by_its_name_and_arguments(self):
        text = ("<command-message>github-work-queue</command-message>\n<command-name>/github-work-queue"
                "</command-name>\n<command-args>milestone 3</command-args>")

        self.assertEqual(om.normalize(text), "/github-work-queue milestone")


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project = Path(self._tmp.name) / "-Users-me-Code-repo"

    def tearDown(self):
        self._tmp.cleanup()

    def session(self, name, *texts, day="2026-11-24"):
        write_session(self.project, name, [human(f"{day}T10:0{i}:00Z", t) for i, t in enumerate(texts)]
                      + [notification(f"{day}T11:00:00Z", "background task done"),
                         assistant(f"{day}T11:01:00Z", output_tokens=1)])

    def test_counts_the_owners_messages_per_category_and_leaves_out_notifications(self):
        self.session("s1", "R1: option A", "R5 confirmed", "fix CI please", "merge it", "Sí al plan")

        result = om.classify_projects([self.project], merged_prs=2)

        self.assertEqual(result["total"], 5)
        self.assertEqual(result["by_category"], {"r1_decision": 1, "r5_confirmation": 1, "pivot": 0,
                                                 "merge_review": 1, "fix_request": 1, "other": 1})
        self.assertEqual(result["per_merged_pr"]["total"], 2.5)
        self.assertEqual(result["share_pct"]["fix_request"], 20.0)

    def test_total_matches_the_human_messages_session_metrics_counts(self):
        self.session("s1", "R1: option A", "hola")
        self.session("s2", "fix CI", day="2026-12-01")

        total = om.classify_projects([self.project], merged_prs=1)["total"]

        self.assertEqual(total, sm.measure([self.project])["human"]["messages"])

    def test_only_counts_the_window(self):
        self.session("s1", "fix CI", day="2026-11-20")
        self.session("s2", "fix CI", "merge it", day="2026-11-25")

        result = om.classify_projects([self.project], since="2026-11-23", until="2026-12-13")

        self.assertEqual(result["total"], 2)
        self.assertIsNone(result["per_merged_pr"])

    def test_lists_a_request_repeated_in_several_sessions_as_a_skill_or_rule_candidate(self):
        self.session("s1", "Fix CI: run 11", "ok")
        self.session("s2", "fix ci: run 52", day="2026-11-25")
        self.session("s3", "Fix CI: run 87", day="2026-11-26")
        self.session("s4", "something said once")

        candidates = om.classify_projects([self.project])["repeated"]

        self.assertEqual(candidates, [{"request": "fix ci: run", "count": 3, "sessions": 3}])

    def test_a_request_repeated_inside_one_session_is_not_a_candidate(self):
        self.session("s1", "hazlo otra vez", "hazlo otra vez", "hazlo otra vez")

        self.assertEqual(om.classify_projects([self.project])["repeated"], [])

    def test_reports_as_text_and_through_the_command_line(self):
        self.session("s1", "R5 confirmed", "fix CI")
        out = io.StringIO()

        with contextlib.redirect_stdout(out):
            code = om.main([str(self.project), "--merged", "4"])

        self.assertEqual(code, 0)
        self.assertIn("Owner messages: 2 (0.50 per merged PR, 4 merged)", out.getvalue())
        self.assertIn("fix_request", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            om.main([str(self.project), "--json"])
        self.assertEqual(json.loads(out.getvalue())["total"], 2)


if __name__ == "__main__":
    unittest.main()
