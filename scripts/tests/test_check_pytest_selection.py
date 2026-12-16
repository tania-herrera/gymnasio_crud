"""Run from the repository root with unittest discovery in scripts/tests."""

import os
import subprocess
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "check_pytest_selection.py"
spec = spec_from_file_location("check_pytest_selection", SCRIPT)
checker = module_from_spec(spec)
spec.loader.exec_module(checker)

FIRST = "gym/tests/test_first.py"
SECOND = "gym/tests/sub/second_test.py"


def config():
    return {
        "repos": [
            {
                "hooks": [
                    {
                        "id": "pytest-fast",
                        "entry": " ".join(checker.ENTRY),
                        "pass_filenames": False,
                        "always_run": True,
                    }
                ]
            }
        ]
    }


class SelectionTests(unittest.TestCase):
    @patch.object(checker.subprocess, "check_output")
    def test_index_patterns(self, output):
        output.return_value = f"{FIRST}\0{SECOND}\0gym/tests/conftest.py\0".encode()
        self.assertEqual(checker.tracked_tests(), {FIRST, SECOND})

    def test_valid_config(self):
        checker.validate_config(config())

    def test_reject_filters_and_manual_selection(self):
        for suffix in (" -k one", f" {FIRST}", " -m fast"):
            data = config()
            data["repos"][0]["hooks"][0]["entry"] += suffix
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                checker.validate_config(data)

    def test_reject_extra_hook_args(self):
        data = config()
        data["repos"][0]["hooks"][0]["args"] = ["-m", "fast"]
        with self.assertRaises(ValueError):
            checker.validate_config(data)

    def test_reject_duplicate_hooks(self):
        data = config()
        data["repos"] *= 2
        with self.assertRaises(ValueError):
            checker.validate_config(data)

    def test_reject_filename_injection(self):
        data = config()
        data["repos"][0]["hooks"][0]["pass_filenames"] = True
        with self.assertRaises(ValueError):
            checker.validate_config(data)

    def test_reject_conditional_execution(self):
        data = config()
        data["repos"][0]["hooks"][0]["always_run"] = False
        with self.assertRaises(ValueError):
            checker.validate_config(data)

    @patch.object(checker.subprocess, "call", return_value=1)
    def test_propagate_pytest_failure(self, call):
        self.assertEqual(checker.run_tests([FIRST, SECOND]), 1)
        call.assert_called_once_with(
            [checker.sys.executable, "-m", "pytest", "-q", FIRST, SECOND]
        )


class GitSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.temp.name)
        subprocess.run(["git", "init", "-q"], check=True)

    def add_test(self, path):
        file = Path(path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("def test_ok(): pass\n", encoding="utf-8")
        subprocess.run(["git", "add", "--", path], check=True)

    def test_new_file_and_untracked_auxiliary(self):
        self.add_test(FIRST)
        Path("gym/tests/test_aux.py").write_text("raise RuntimeError()\n")
        self.assertEqual(checker.selected_tests(), [FIRST])
        self.add_test(SECOND)
        self.assertEqual(checker.selected_tests(), sorted([FIRST, SECOND]))

    def test_rename_and_delete(self):
        self.add_test(FIRST)
        Path(SECOND).parent.mkdir(parents=True)
        subprocess.run(["git", "mv", FIRST, SECOND], check=True)
        self.assertEqual(checker.selected_tests(), [SECOND])
        subprocess.run(["git", "rm", "-f", SECOND], check=True)
        with self.assertRaisesRegex(ValueError, "No shared tests"):
            checker.selected_tests()

    def test_missing_tracked_file(self):
        self.add_test(FIRST)
        Path(FIRST).unlink()
        with self.assertRaisesRegex(ValueError, "Missing tracked test"):
            checker.selected_tests()

    def test_empty_index(self):
        with self.assertRaisesRegex(ValueError, "No shared tests"):
            checker.selected_tests()
