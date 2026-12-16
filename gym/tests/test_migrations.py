"""Regression coverage for the integrated migration graph."""

import pytest
from django.core.management import call_command
from django.db.migrations.loader import MigrationLoader


def test_api_migrations_have_no_conflicting_leaves():
    """Parallel story migrations must converge before integration."""
    conflicts = MigrationLoader(None).detect_conflicts()
    assert "api" not in conflicts, conflicts


@pytest.mark.django_db
def test_api_models_have_no_pending_migrations():
    """Model metadata and the integrated migration state must agree."""
    call_command(
        "makemigrations",
        "api",
        check=True,
        dry_run=True,
        interactive=False,
        verbosity=0,
    )
