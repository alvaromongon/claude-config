"""Tests for lowered_bar.py: unit tests on diff fixtures, component tests on a throwaway git repo."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import lowered_bar  # noqa: E402


def diff(path: str, removed: list[str] = (), added: list[str] = (), *, old_start: int = 1,
         new_start: int = 1, header: str = "") -> str:
    """Build a one-hunk unified diff (-U0 style) for one file."""
    lines = [f"diff --git a/{path} b/{path}"]
    if header:
        lines.append(header)
    lines += [f"--- a/{path}", f"+++ b/{path}",
              f"@@ -{old_start},{len(removed)} +{new_start},{len(added)} @@"]
    lines += [f"-{line}" for line in removed] + [f"+{line}" for line in added]
    return "\n".join(lines) + "\n"


def kinds(diff_text: str) -> list[str]:
    return [f.kind for f in lowered_bar.find(diff_text)]


class SkippedOrFocusedTests(unittest.TestCase):
    def test_flags_xunit_skip(self):
        self.assertEqual(kinds(diff("tests/A.Tests/FooTests.cs", added=['    [Fact(Skip = "flaky")]'])),
                         ["skipped test"])

    def test_flags_nunit_and_mstest_ignore(self):
        self.assertEqual(kinds(diff("tests/FooTests.cs", added=["    [Ignore(\"later\")]", "    [Explicit]"])),
                         ["skipped test", "skipped test"])

    def test_flags_js_skip_only_todo(self):
        added = ["test.skip('a', () => {});", "it.only('b', () => {});", "describe.skip('c', () => {});",
                 "xit('d', () => {});", "test.todo('e');", "fdescribe('f', () => {});"]
        self.assertEqual(kinds(diff("test/foo.test.js", added=added)), ["skipped test"] * 6)

    def test_flags_node_test_options(self):
        added = ["test('a', { skip: true }, () => {});", "test('b', { only: true }, () => {});",
                 "test('c', { todo: 'later' }, () => {});", "  t.skip('not now');"]
        self.assertEqual(kinds(diff("test/foo.test.js", added=added)), ["skipped test"] * 4)

    def test_ignores_words_that_only_look_like_skip(self):
        added = ["const skipped = items.filter(isSkippable);", "// we skip blank lines", "test('skips blanks', () => {});"]
        self.assertEqual(kinds(diff("src/foo.js", added=added) + diff("test/foo.test.js", added=added[2:])), [])

    def test_skipping_an_existing_test_is_one_finding_not_also_a_deletion(self):
        self.assertEqual(kinds(diff("test/foo.test.js", removed=["test('a', () => {});"],
                                    added=["test.skip('a', () => {});"])), ["skipped test"])

    def test_removing_a_skip_is_not_a_finding(self):
        self.assertEqual(kinds(diff("test/foo.test.js", removed=["test.skip('a', () => {});"],
                                    added=["test('a', () => {});"])), [])


class Suppressions(unittest.TestCase):
    def test_flags_csharp_suppressions(self):
        added = ["#pragma warning disable CA1822", '[SuppressMessage("Style", "IDE0060")]',
                 "    <NoWarn>$(NoWarn);CS1591</NoWarn>", "[ExcludeFromCodeCoverage]", "// ReSharper disable once All"]
        self.assertEqual(kinds(diff("src/Foo.cs", added=added)), ["suppression"] * 5)

    def test_flags_js_suppressions(self):
        added = ["// eslint-disable-next-line no-console", "// @ts-ignore", "// @ts-expect-error",
                 "// @ts-nocheck", "/* c8 ignore next */", "/* istanbul ignore next */"]
        self.assertEqual(kinds(diff("src/foo.ts", added=added)), ["suppression"] * 6)

    def test_suppressions_in_test_files_are_not_findings(self):
        # Type-level tests assert that a line does not compile; that is a test, not a lowered bar.
        added = ["// @ts-expect-error EUR and USD amounts cannot be added",
                 "// eslint-disable-next-line no-control-regex"]
        self.assertEqual(kinds(diff("src/tests/money.test.ts", added=added)), [])

    def test_pragma_restore_is_not_a_finding(self):
        self.assertEqual(kinds(diff("src/Foo.cs", added=["#pragma warning restore CA1822"])), [])


class DeletedTests(unittest.TestCase):
    def test_flags_deleted_test_file(self):
        text = diff("test/foo.test.js", removed=["test('a', () => {});"], header="deleted file mode 100644")
        self.assertEqual(kinds(text), ["deleted test"])

    def test_deleted_non_test_file_is_not_a_finding(self):
        self.assertEqual(kinds(diff("src/old.js", removed=["export const a = 1;"],
                                    header="deleted file mode 100644")), [])

    def test_flags_deleted_test_cases(self):
        removed = ["    [Fact]", "    public void Adds() {}", "    [Theory]", "    public void Divides() {}"]
        self.assertEqual(kinds(diff("tests/CalcTests.cs", removed=removed)), ["deleted test"])

    def test_a_test_moved_to_another_file_is_not_a_finding(self):
        text = diff("test/a.test.js", removed=["test('x', () => {});"]) + \
            diff("test/b.test.js", added=["test('x', () => {});"])
        self.assertEqual(kinds(text), [])

    def test_a_renamed_test_file_is_not_a_finding(self):
        text = ("diff --git a/test/a.test.js b/test/b.test.js\nsimilarity index 100%\n"
                "rename from test/a.test.js\nrename to test/b.test.js\n")
        self.assertEqual(kinds(text), [])


class LoweredThresholds(unittest.TestCase):
    def test_flags_lowered_coverage_threshold(self):
        text = diff("package.json", removed=['"test": "node --test --test-coverage-lines=80"'],
                    added=['"test": "node --test --test-coverage-lines=70"'])
        self.assertEqual(kinds(text), ["lowered threshold"])

    def test_flags_lowered_coverage_env(self):
        text = diff(".github/workflows/ci.yml", removed=["  COVERAGE_THRESHOLD: 80"], added=["  COVERAGE_THRESHOLD: 75"])
        self.assertEqual(kinds(text), ["lowered threshold"])

    def test_flags_loosened_k6_latency_and_error_rate(self):
        text = diff("tests/Api.LoadTests/scripts/slo-load-test.js",
                    removed=["    http_req_duration: ['p(95)<300'],", "    http_req_failed: ['rate<0.01'],"],
                    added=["    http_req_duration: ['p(95)<500'],", "    http_req_failed: ['rate<0.05'],"])
        self.assertEqual(kinds(text), ["lowered threshold", "lowered threshold"])

    def test_raised_thresholds_are_not_findings(self):
        text = diff("package.json", removed=["--test-coverage-lines=80"], added=["--test-coverage-lines=85"]) + \
            diff("load.js", removed=["http_req_duration: ['p(95)<300'],"], added=["http_req_duration: ['p(95)<250'],"])
        self.assertEqual(kinds(text), [])

    def test_flags_removed_threshold(self):
        text = diff(".github/workflows/ci.yml", removed=["  COVERAGE_THRESHOLD: 80"])
        self.assertEqual(kinds(text), ["lowered threshold"])

    def test_numbers_unrelated_to_thresholds_are_ignored(self):
        text = diff("src/foo.js", removed=["const retries = 5;"], added=["const retries = 3;"])
        self.assertEqual(kinds(text), [])


class DependencyManifests(unittest.TestCase):
    def test_package_version_bump_named_coverage_is_not_a_finding(self):
        text = diff("Directory.Packages.props",
                    removed=['    <PackageVersion Include="Microsoft.Testing.Extensions.CodeCoverage" Version="18.12.0" />'],
                    added=['    <PackageVersion Include="Microsoft.Testing.Extensions.CodeCoverage" Version="18.11.2" />'])
        self.assertEqual(kinds(text), [])

    def test_package_reference_bump_named_coverage_is_not_a_finding(self):
        text = diff("tests/Api.Tests/Api.Tests.csproj",
                    removed=['<PackageReference Include="coverlet.collector.coverage" Version="6.1.0" />'],
                    added=['<PackageReference Include="coverlet.collector.coverage" Version="6.0.0" />'])
        self.assertEqual(kinds(text), [])

    def test_npm_dependency_bump_named_coverage_is_not_a_finding(self):
        text = diff("package.json", removed=['    "@vitest/coverage-v8": "^2.1.0",'],
                    added=['    "@vitest/coverage-v8": "^2.0.5",'])
        self.assertEqual(kinds(text), [])

    def test_lock_files_are_ignored(self):
        text = diff("package-lock.json", removed=['      "version": "2.1.0", "coverage": 1'],
                    added=['      "version": "2.0.0", "coverage": 0']) + \
            diff("tests/Api.Tests/packages.lock.json", removed=['"Coverage": { "resolved": "18.12.0" }'],
                 added=['"Coverage": { "resolved": "18.11.0" }'])
        self.assertEqual(kinds(text), [])

    def test_a_coverage_script_in_package_json_is_still_checked(self):
        text = diff("package.json", removed=['"test:coverage": "node --test --test-coverage-lines=80",'],
                    added=['"test:coverage": "node --test --test-coverage-lines=70",'])
        self.assertEqual(kinds(text), ["lowered threshold"])


class SloConstants(unittest.TestCase):
    def test_flags_loosened_k6_slo_constants(self):
        text = diff("tests/Api.LoadTests/scripts/best-stories.js",
                    removed=["  p95Ms: 50,", "  maxErrorRate: 0.001,"],
                    added=["  p95Ms: 500,", "  maxErrorRate: 0.5,"])
        self.assertEqual(kinds(text), ["lowered threshold", "lowered threshold"])

    def test_flags_loosened_csharp_slo_objective(self):
        text = diff("tests/Shop.LoadTests/Sync/OrderSyncSloTests.cs",
                    removed=['        MeasureAsync("Regular run", "B", orders: 10, objective: TimeSpan.FromSeconds(10));'],
                    added=['        MeasureAsync("Regular run", "B", orders: 10, objective: TimeSpan.FromSeconds(20));'])
        self.assertEqual(kinds(text), ["lowered threshold"])

    def test_tightened_slo_constants_are_not_findings(self):
        text = diff("tests/Api.LoadTests/scripts/best-stories.js",
                    removed=["  p99Ms: 100,", "  maxErrorRate: 0.01,"], added=["  p99Ms: 80,", "  maxErrorRate: 0.001,"])
        self.assertEqual(kinds(text), [])

    def test_slo_like_names_outside_tests_are_ignored(self):
        text = diff("src/config.js", removed=["  p95Ms: 50,"], added=["  p95Ms: 500,"])
        self.assertEqual(kinds(text), [])


class CustomTestAttributes(unittest.TestCase):
    def test_flags_deleted_test_with_custom_fact(self):
        text = diff("tests/Shop.LoadTests/SloTests.cs", removed=["    [SloFact]", "    public void Backlog() { }"])
        self.assertEqual(kinds(text), ["deleted test"])

    def test_flags_custom_fact_with_skip(self):
        text = diff("tests/Shop.UnitTests/FooTests.cs", added=['    [CiOnlyFact(Skip = "later")]'])
        self.assertEqual(kinds(text), ["skipped test"])

    def test_flags_test_switched_to_a_custom_conditional_attribute(self):
        text = diff("tests/Shop.UnitTests/FooTests.cs", removed=["    [Fact]"], added=["    [CiOnlyFact]"])
        self.assertEqual(kinds(text), ["skipped test"])

    def test_new_test_with_custom_attribute_is_not_a_finding(self):
        text = diff("tests/Shop.UnitTests/FooTests.cs", added=["    [LinuxOnlyFact]", "    public void Loads() { }"])
        self.assertEqual(kinds(text), [])

    def test_a_custom_theory_kept_as_is_is_not_a_finding(self):
        text = diff("tests/Shop.UnitTests/FooTests.cs", removed=["    [LinuxOnlyTheory]"], added=["    [LinuxOnlyTheory]  "])
        self.assertEqual(kinds(text), [])


class Scope(unittest.TestCase):
    def test_markdown_and_the_guard_itself_are_ignored(self):
        text = diff("README.md", added=["Use `test.skip(` never; `#pragma warning disable` is blocked."]) + \
            diff("build/lowered-bar.py", added=['    r"#pragma warning disable",'])
        self.assertEqual(kinds(text), [])

    def test_reports_file_and_new_line_number(self):
        found = lowered_bar.find(diff("test/foo.test.js", added=["x", "test.skip('a', () => {});"], new_start=10))
        self.assertEqual((found[0].path, found[0].line), ("test/foo.test.js", 11))


class Trailers(unittest.TestCase):
    def test_reads_lowered_bar_trailers(self):
        log = "Drop the obsolete parser test\n\nLowered-bar: the parser was removed in #12\n\x00Other\n"
        self.assertEqual(lowered_bar.trailers(log), ["the parser was removed in #12"])

    def test_no_trailer(self):
        self.assertEqual(lowered_bar.trailers("fix: x\n\nLowered bar is mentioned in prose\n"), [])


class Component(unittest.TestCase):
    """Runs the script as CI does, against a throwaway repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env = env | {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                          "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
                          "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        self.git("init", "-q", "-b", "main")
        self.write("test/a.test.js", "test('a', () => {});\n")
        self.commit("init")
        self.git("checkout", "-q", "-b", "feature")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout

    def write(self, path: str, content: str) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(textwrap.dedent(content))

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def run_guard(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPTS / "lowered_bar.py"), "--base", "main"],
                              cwd=self.repo, env=self.env, capture_output=True, text=True)

    def test_clean_branch_passes(self):
        self.write("test/a.test.js", "test('a', () => {});\ntest('b', () => {});\n")
        self.commit("add a test")
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_lowered_bar_fails_with_location(self):
        self.write("test/a.test.js", "test.skip('a', () => {});\n")
        self.commit("skip it")
        result = self.run_guard()
        self.assertEqual(result.returncode, 1)
        self.assertIn("test/a.test.js:1: skipped test", result.stdout)

    def test_trailer_accepts_and_is_reported(self):
        self.write("test/a.test.js", "test.skip('a', () => {});\n")
        self.commit("skip it\n\nLowered-bar: upstream outage, tracked in #7")
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("accepted by Lowered-bar trailer: upstream outage, tracked in #7", result.stdout)

    def test_unknown_base_is_a_usage_error(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "lowered_bar.py"), "--base", "nope"],
                                cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
