"""Logging configuration."""

import logging
import os
import sys
from pathlib import Path

from django.conf import settings

# Ruta absoluta: <repo_root>/logs/app.log
LOG_PATH: Path = settings.BASE_DIR / "logs" / "app.log"

_configured = False


def setup(path: Path = LOG_PATH) -> logging.Logger:
    """Configure the 'api' logger to file + console and return it.

    Idempotent: calling it twice keeps the existing handlers.
    """
    global _configured
    logger = logging.getLogger("api")

    if _configured:
        return logger

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    file_handler = logging.FileHandler(path, encoding="utf-8")
    file_handler.setFormatter(fmt)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)

    level = logging.DEBUG if getattr(settings, "DEBUG", False) else logging.INFO
    logger.setLevel(level)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    _configured = True
    return logger


def get() -> logging.Logger:
    """Return the 'api' logger (setup() is called automatically via AppConfig.ready)."""
    return logging.getLogger("api")
