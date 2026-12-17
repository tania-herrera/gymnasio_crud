"""Logging configuration."""

import logging
import os
import sys
from pathlib import Path

from django.conf import settings

# En desarrollo: gym_api_rest/gym/api/logs.py → .parent.parent = gym/
# En Docker:     /app/api/logs.py              → .parent.parent = /app/
# La variable LOG_PATH permite sobreescribir la ruta en cualquier entorno.
_default_log_path = Path(__file__).resolve().parent.parent / "logs" / "app.log"
LOG_PATH: Path = Path(os.getenv("LOG_PATH", str(_default_log_path)))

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
