"""Public contract for status codes and the history constraint."""

import pytest
from django.db import models
from django.db.migrations.writer import MigrationWriter

from api.models.contract_status import ContractStatus, contract_status_constraint


CODES = ("pending_payment", "pending_start", "active", "expired", "cancelled")


def test_contract_status_codes():
    assert tuple(ContractStatus.values) == CODES
    for code in CODES:
        assert ContractStatus(code).name == code.upper()


@pytest.mark.parametrize(
    "value",
    ["", "unknown", "ACTIVE", "Cancelled", " active", "active ", "áctive", None],
)
def test_noncanonical_status_is_rejected(value):
    with pytest.raises(ValueError):
        ContractStatus(value)


def test_constraint_freezes_exact_codes_in_migrations():
    constraint = contract_status_constraint()
    assert isinstance(constraint, models.CheckConstraint)
    assert constraint.name == "contract_history_status_exact"
    source, _ = MigrationWriter.serialize(constraint)
    assert "api.models.contract_status" not in source
    assert "HEX" in source
    assert constraint.condition.lhs.get_source_expressions() == [models.F("status")]
    for code in CODES:
        assert code.encode("ascii").hex().upper() in source


@pytest.mark.django_db
def test_constraint_compares_exact_values():
    condition = models.Q(contract_status_constraint().condition)
    for code in CODES:
        assert condition.check({"status": code})
    for value in ("ACTIVE", "cancelled ", "áctive", "unknown", ""):
        assert not condition.check({"status": value})
