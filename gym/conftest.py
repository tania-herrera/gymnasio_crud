""" "Pytest configuration for the gym app."""

import django
import os
import sys
from pathlib import Path

# Ensure gym/ is on sys.path when pytest runs from the project root
GYM_DIR = Path(__file__).resolve().parent
if str(GYM_DIR) not in sys.path:
    sys.path.insert(0, str(GYM_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
