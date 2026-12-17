"""Contract input schema tests for US-07."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from api.schemas import contracts


@pytest.fixture
def payload():
    return {
        "member_id": 1,
        "instalment_plan_id": 2,
        "venue_id": 3,
        "start_date": "2026-12-16T12:00:00+01:00",
        "payment": {"amount": "120.00"},
    }


def test_valid_contract_input(payload):
    result = contracts.ContractIn.model_validate(payload)

    assert result.member_id == 1
    assert result.instalment_plan_id == 2
    assert result.venue_id == 3
    assert result.start_date.utcoffset() is not None
    assert result.payment.amount == Decimal("120.00")
    assert isinstance(result.payment.amount, Decimal)


@pytest.mark.parametrize(
    "field",
    ["member_id", "instalment_plan_id", "venue_id"],
)
@pytest.mark.parametrize("value", [0, -1])
def test_invalid_reference_ids(payload, field, value):
    payload[field] = value

    with pytest.raises(ValidationError):
        contracts.ContractIn.model_validate(payload)


def test_start_date_requires_timezone(payload):
    payload["start_date"] = "2026-12-16T12:00:00"

    with pytest.raises(ValidationError):
        contracts.ContractIn.model_validate(payload)


@pytest.mark.parametrize(
    "amount",
    ["0.00", "-1.00", "120.001", "100000000.00"],
)
def test_invalid_payment_amount(payload, amount):
    payload["payment"]["amount"] = amount

    with pytest.raises(ValidationError):
        contracts.ContractIn.model_validate(payload)


@pytest.mark.parametrize(
    "field",
    [
        "member_id",
        "instalment_plan_id",
        "venue_id",
        "start_date",
        "payment",
    ],
)
def test_required_contract_fields(payload, field):
    del payload[field]

    with pytest.raises(ValidationError):
        contracts.ContractIn.model_validate(payload)


def test_payment_requires_amount(payload):
    payload["payment"] = {}

    with pytest.raises(ValidationError):
        contracts.ContractIn.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", 100),
        ("end_date", "2027-03-16T12:00:00+01:00"),
        ("status", "active"),
        ("current_status", "active"),
        ("formalization_date", "2026-12-16T12:00:00+01:00"),
    ],
)
def test_server_managed_contract_fields_are_ignored(payload, field, value):
    payload[field] = value

    result = contracts.ContractIn.model_validate(payload)

    assert field not in result.model_dump()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", 100),
        ("contract_id", 100),
        ("payment_date", "2026-12-16T12:00:00+01:00"),
    ],
)
def test_server_managed_payment_fields_are_ignored(payload, field, value):
    payload["payment"][field] = value

    result = contracts.ContractIn.model_validate(payload)

    assert field not in result.payment.model_dump()
    assert result.payment.amount == Decimal("120.00")
