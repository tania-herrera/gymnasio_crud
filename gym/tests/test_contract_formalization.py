"""Atomic contract formalization tests for US-07."""

from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from api.models.contract_status import ContractStatus
from api.models import Contract, ContractStatusHistory, Payment
from api.services import contract_service
from tests.test_contract_integrity import create_contract


pytestmark = pytest.mark.django_db

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 12, 16, 12, tzinfo=MADRID)


def build_formalization_payload(contract):
    data = {
        "member_id": contract.member_id,
        "instalment_plan_id": contract.instalment_plan_id,
        "venue_id": contract.venue_id,
        "start_date": NOW,
        "amount": Decimal("120.00"),
        "now": NOW,
    }

    contract.delete()

    return data


@pytest.fixture
def payload(db):
    return build_formalization_payload(create_contract())


def assert_no_records():
    assert Contract.objects.count() == 0
    assert ContractStatusHistory.objects.count() == 0
    assert Payment.objects.count() == 0


@pytest.mark.parametrize(
    "offset, expected_status",
    [
        (0, ContractStatus.ACTIVE),
        (1, ContractStatus.PENDING_START),
    ],
)
def test_successful_formalization(payload, offset, expected_status):
    payload["start_date"] += timedelta(days=offset)

    result = contract_service.formalize_contract(**payload)

    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert result.payment.amount == Decimal("120.00")
    assert result.payment.payment_date == NOW

    assert result.member_id == payload["member_id"]
    assert result.venue_id == payload["venue_id"]
    assert result.instalment_plan_id == payload["instalment_plan_id"]

    assert result.end_date == contract_service.calculate_end_date(
        payload["start_date"], 3
    )

    statuses = list(
        ContractStatusHistory.objects.filter(contract=result)
        .order_by("changed_at", "pk")
        .values_list("status", flat=True)
    )

    assert statuses == [
        ContractStatus.PENDING_PAYMENT,
        expected_status,
    ]


@pytest.mark.parametrize(
    "field",
    ["member_id", "instalment_plan_id", "venue_id"],
)
def test_missing_reference_is_rejected(payload, field):
    payload[field] = 999999

    with pytest.raises(LookupError):
        contract_service.formalize_contract(**payload)

    assert_no_records()


def test_disabled_plan_is_rejected(payload):
    from api.models import InstalmentPlan

    InstalmentPlan.objects.filter(pk=payload["instalment_plan_id"]).update(status=False)

    with pytest.raises(ValueError):
        contract_service.formalize_contract(**payload)

    assert_no_records()


def test_past_start_is_rejected(payload):
    payload["start_date"] -= timedelta(days=1)

    with pytest.raises(ValueError):
        contract_service.formalize_contract(**payload)

    assert_no_records()


@pytest.mark.parametrize(
    "amount",
    [
        "0.00",
        "-1.00",
        "100.00",
        "130.00",
        "120.001",
    ],
)
def test_invalid_payment_rolls_back(payload, amount):
    from api.services.payment_service import PaymentRegistrationError

    payload["amount"] = Decimal(amount)

    with pytest.raises(PaymentRegistrationError):
        contract_service.formalize_contract(**payload)

    assert_no_records()


def test_overlapping_contract_is_rejected(payload):
    contract_service.formalize_contract(**payload)

    payload["start_date"] += timedelta(days=1)

    with pytest.raises(ValueError):
        contract_service.formalize_contract(**payload)

    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2


def test_payment_failure_rolls_back_everything(payload):
    with patch(
        "api.services.contract_service.register_payment",
        side_effect=RuntimeError("Payment failure"),
    ):
        with pytest.raises(RuntimeError, match="Payment failure"):
            contract_service.formalize_contract(**payload)

    assert_no_records()


def test_final_history_failure_rolls_back_payment(payload):
    original_create = ContractStatusHistory.objects.create

    def fail_final_status(**kwargs):
        if kwargs["status"] != ContractStatus.PENDING_PAYMENT:
            raise RuntimeError("History failure")

        return original_create(**kwargs)

    with patch.object(
        ContractStatusHistory.objects,
        "create",
        side_effect=fail_final_status,
    ):
        with pytest.raises(RuntimeError, match="History failure"):
            contract_service.formalize_contract(**payload)

    assert_no_records()
