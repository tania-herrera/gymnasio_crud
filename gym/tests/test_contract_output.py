"""Contract output schema tests for US-07."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from api.schemas import contracts


@pytest.fixture
def output():
    return {
        "id": 25,
        "member_id": 1,
        "venue_id": 3,
        "plan": {
            "id": 2,
            "name": "Quarterly Plan",
            "duration": 3,
            "price": "120.00",
        },
        "start_date": "2026-12-16T12:00:00+01:00",
        "end_date": "2027-03-16T12:00:00+01:00",
        "current_status": "active",
        "payment": {
            "id": 18,
            "amount": "120.00",
            "payment_date": "2026-12-16T12:00:00+01:00",
        },
        "cancellation": None,
    }


@pytest.mark.parametrize(
    "status",
    ["active", "pending_start", "expired"],
)
def test_valid_contract_output(output, status):
    output["current_status"] = status

    result = contracts.ContractOut.model_validate(output)

    assert result.id == 25
    assert result.member_id == 1
    assert result.venue_id == 3
    assert result.plan.id == 2
    assert result.current_status == status
    assert result.payment.amount == Decimal("120.00")


def test_formalization_date_is_derived_from_payment(output):
    result = contracts.ContractOut.model_validate(output)

    assert result.formalization_date == result.payment.payment_date


def test_money_is_serialized_as_decimal_string(output):
    result = contracts.ContractOut.model_validate(output)
    body = result.model_dump(mode="json")

    assert body["plan"]["price"] == "120.00"
    assert body["payment"]["amount"] == "120.00"


@pytest.mark.parametrize("field", ["member_id", "venue_id"])
def test_required_contract_references(output, field):
    del output[field]

    with pytest.raises(ValidationError):
        contracts.ContractOut.model_validate(output)


@pytest.mark.parametrize(
    "status",
    ["pending_payment", "unknown", "ACTIVE"],
)
def test_invalid_public_contract_status(output, status):
    output["current_status"] = status

    with pytest.raises(ValidationError):
        contracts.ContractOut.model_validate(output)


def test_cancelled_contract_preserves_payment(output):
    output["current_status"] = "cancelled"
    output["cancellation"] = {
        "changed_at": "2026-12-17T12:00:00+01:00",
        "observation": "Cancellation requested by member.",
    }

    result = contracts.ContractOut.model_validate(output)

    assert result.current_status == "cancelled"
    assert result.cancellation is not None
    assert result.payment.id == 18


def test_cancelled_contract_requires_details(output):
    output["current_status"] = "cancelled"

    with pytest.raises(ValidationError):
        contracts.ContractOut.model_validate(output)
