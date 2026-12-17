"""Django settings test"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from config import __version__


def test_version():
    """Version test"""
    assert __version__ == "0.1.0"


@pytest.mark.parametrize(
    ("debug", "available", "enabled"),
    [("False", True, False), ("True", False, False), ("True", True, True)],
)
def test_debug_toolbar_optional(debug, available, enabled):
    """Check startup in a fresh process with controlled toolbar availability."""
    script = """
import importlib.util
import sys

original = importlib.util.find_spec
if sys.argv[1] == "False":
    def find_spec(name, *args, **kwargs):
        if name == "debug_toolbar":
            return None
        return original(name, *args, **kwargs)
    importlib.util.find_spec = find_spec

import django
django.setup()
from django.conf import settings
from django.urls import get_resolver

expected = sys.argv[2] == "True"
assert settings.DEBUG_TOOLBAR_ENABLED == expected
assert ("debug_toolbar" in settings.INSTALLED_APPS) == expected
assert ("debug_toolbar.middleware.DebugToolbarMiddleware" in settings.MIDDLEWARE) == expected
assert ("__debug__" in str(get_resolver().url_patterns)) == expected
"""
    env = dict(os.environ, DEBUG=debug, DB_HOST="", PYTHON_DOTENV_DISABLED="1")
    subprocess.run(
        [sys.executable, "-c", script, str(available), str(enabled)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        check=True,
    )
