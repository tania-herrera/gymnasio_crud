"""Run from the repository root with unittest discovery in scripts/tests."""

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


def config(*files):
    entry = "uv run --project gym pytest -q " + " ".join(files)
    return {"repos": [{"hooks": [{"id": "pytest-fast", "entry": entry}]}]}


class SelectionTests(unittest.TestCase):
    @patch.object(checker.subprocess, "check_output")
    def test_index_patterns(self, output):
        output.return_value = f"{FIRST}\0{SECOND}\0gym/tests/conftest.py\0".encode()
        self.assertEqual(checker.tracked_tests(), {FIRST, SECOND})

    def test_new_file_included(self):
        files = checker.selected_tests(config(SECOND, FIRST))
        self.assertEqual(list(checker.discrepancies({FIRST, SECOND}, files)), [])

    def test_new_file_omitted(self):
        errors = list(checker.discrepancies({FIRST, SECOND}, [FIRST]))
        self.assertEqual(errors, [f"Missing from pytest-fast: {SECOND}"])

    def test_rename_with_same_count(self):
        errors = list(checker.discrepancies({SECOND}, [FIRST]))
        self.assertEqual(
            errors,
            [
                f"Missing from pytest-fast: {SECOND}",
                f"Not a shared test in the Git index: {FIRST}",
            ],
        )

    def test_deleted_or_untracked(self):
        errors = list(checker.discrepancies({FIRST}, [FIRST, SECOND]))
        self.assertEqual(errors, [f"Not a shared test in the Git index: {SECOND}"])

    def test_duplicate(self):
        errors = list(checker.discrepancies({FIRST}, [FIRST, FIRST]))
        self.assertEqual(errors, [f"Duplicate in pytest-fast: {FIRST}"])

    def test_reject_partial_or_empty_selection(self):
        for args in [(), (FIRST, "-k", "one"), (FIRST + "::test_one",)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                checker.selected_tests(config(*args))

    def test_reject_extra_hook_args(self):
        data = config(FIRST)
        data["repos"][0]["hooks"][0]["args"] = ["-m", "fast"]
        with self.assertRaises(ValueError):
            checker.selected_tests(data)
