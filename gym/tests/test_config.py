"""Django settings test"""

from config import __version__


def test_version():
    """Version test"""
    assert __version__ == "0.1.0"
