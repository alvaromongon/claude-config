"""Unit tests of how an implementation's first edit is classified."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import first_edit  # noqa: E402


def bash(command, result=""):
    return {"tool": "Bash", "input": {"command": command}, "result": result}


TEST = bash("cat > src/tests/a.test.ts <<'EOF'")
CODE = {"tool": "Edit", "input": {"file_path": "/repo/src/a.ts"}, "result": ""}
RED = bash("npm test", "ℹ fail 1")


class Classify(unittest.TestCase):
    def test_a_test_seen_failing_before_the_code(self):
        self.assertEqual(first_edit.classify([TEST, RED, CODE]), ("test-first", True))

    def test_a_test_not_seen_failing_before_the_code(self):
        self.assertEqual(first_edit.classify([TEST, CODE, RED]), ("test-first", False))

    def test_a_failing_run_before_any_test_is_not_red(self):
        self.assertEqual(first_edit.classify([RED, TEST, CODE]), ("test-first", False))

    def test_code_first(self):
        self.assertEqual(first_edit.classify([CODE, TEST, RED]), ("code-first", False))

    def test_one_command_that_writes_both_is_unclear(self):
        self.assertEqual(first_edit.classify([bash("cat > src/tests/a.test.ts; cat > src/a.ts")]), ("unclear", False))

    def test_reading_is_not_editing_and_code_alone_is_left_out(self):
        self.assertIsNone(first_edit.classify([bash("cat src/tests/a.test.ts"), CODE]))


if __name__ == "__main__":
    unittest.main()
