"""Validate and run shared pytest files selected from the Git index."""

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath

import yaml

ENTRY = [
    "uv",
    "run",
    "--project",
    "gym",
    "python",
    "scripts/check_pytest_selection.py",
    "--run",
]


def tracked_tests():
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "-z", "--", "gym/tests/"]
    )
    return {
        path
        for path in os.fsdecode(paths).split("\0")
        if any(PurePosixPath(path).match(p) for p in ("test_*.py", "*_test.py"))
    }


def validate_config(config):
    hooks = [
        hook
        for repo in config["repos"]
        for hook in repo["hooks"]
        if hook["id"] == "pytest-fast"
    ]
    if len(hooks) != 1:
        raise ValueError("Expected exactly one pytest-fast hook")
    hook = hooks[0]
    if (
        shlex.split(hook["entry"]) != ENTRY
        or hook.get("args")
        or hook.get("pass_filenames") is not False
        or hook.get("always_run") is not True
    ):
        raise ValueError("Expected automatic pytest-fast selection without filters")


def selected_tests():
    files = sorted(tracked_tests())
    if not files:
        raise ValueError("No shared tests in the Git index")
    missing = [path for path in files if not Path(path).is_file()]
    if missing:
        raise ValueError("Missing tracked test files: " + ", ".join(missing))
    return files


def run_tests(files):
    return subprocess.call([sys.executable, "-m", "pytest", "-q", *files])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    try:
        config = yaml.safe_load(Path(".pre-commit-config.yaml").read_text("utf-8"))
        validate_config(config)
        files = selected_tests()
        if args.run:
            return run_tests(files)
    except (
        OSError,
        subprocess.CalledProcessError,
        yaml.YAMLError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        sys.exit(f"Cannot check pytest-fast: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
