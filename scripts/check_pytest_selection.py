"""Check pytest-fast against the Git index without importing test modules."""

import os
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

import yaml


def tracked_tests():
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "-z", "--", "gym/tests/"]
    )
    return {
        path
        for path in os.fsdecode(paths).split("\0")
        if any(PurePosixPath(path).match(p) for p in ("test_*.py", "*_test.py"))
    }


def selected_tests(config):
    hooks = [
        hook
        for repo in config["repos"]
        for hook in repo["hooks"]
        if hook["id"] == "pytest-fast"
    ]
    if len(hooks) != 1:
        raise ValueError("Expected exactly one pytest-fast hook")
    hook = hooks[0]
    if not isinstance(hook.get("entry"), str):
        raise ValueError("Missing pytest-fast entry")
    command = shlex.split(hook["entry"])
    prefix = ["uv", "run", "--project", "gym", "pytest", "-q"]
    if command[: len(prefix)] != prefix or hook.get("args"):
        raise ValueError("Expected uv run --project gym pytest -q with files only")
    files = command[len(prefix) :]
    if not files or any(path.startswith("-") or "::" in path for path in files):
        raise ValueError("List complete test files without filters or node IDs")
    return files


def discrepancies(tracked, selected):
    counts = Counter(selected)
    for path in sorted(tracked - counts.keys()):
        yield f"Missing from pytest-fast: {path}"
    for path in sorted(counts.keys() - tracked):
        yield f"Not a shared test in the Git index: {path}"
    for path, count in counts.items():
        if count > 1:
            yield f"Duplicate in pytest-fast: {path}"


def main():
    try:
        config = yaml.safe_load(Path(".pre-commit-config.yaml").read_text("utf-8"))
        errors = list(discrepancies(tracked_tests(), selected_tests(config)))
    except (
        OSError,
        subprocess.CalledProcessError,
        yaml.YAMLError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        sys.exit(f"Cannot check pytest-fast: {exc}")
    if errors:
        sys.exit("\n".join([*errors, "Update pytest-fast in .pre-commit-config.yaml."]))


if __name__ == "__main__":
    main()
