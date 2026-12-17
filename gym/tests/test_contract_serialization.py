"""Contract serialization tests for US-07."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from api.models.contract_status import ContractStatus
from api.models import Contract, ContractStatusHistory, Payment
from api.schemas import contracts
from api.services.contract_service import formalize_contract
from tests.test_contract_formalization import NOW, build_formalization_payload
from tests.test_contract_integrity import create_contract


pytestmark = pytest.mark.django_db


@pytest.fixture
def contract(db):
    return create_contract()


@pytest.fixture
def payload(contract):
    return build_formalization_payload(contract)


@pytest.mark.parametrize(
    ("days", "expected_status"),
    [
        (0, ContractStatus.ACTIVE),
        (1, ContractStatus.PENDING_START),
    ],
)
def test_serialize_formalized_contract(payload, days, expected_status):
    payload["start_date"] = NOW + timedelta(days=days)

    created = formalize_contract(**payload)

    result = contracts.serialize_contract(created)

    assert result.id == created.pk
    assert result.member_id == created.member_id
    assert result.venue_id == created.venue_id
    assert result.plan.id == created.instalment_plan_id
    assert result.current_status == expected_status
    assert result.payment.amount == payload["amount"]
    assert result.formalization_date == result.payment.payment_date


def test_serialize_cancelled_contract(payload):
    created = formalize_contract(**payload)

    ContractStatusHistory.objects.create(
        contract=created,
        status=ContractStatus.CANCELLED,
        changed_at=NOW + timedelta(days=1),
        observation="Cancellation requested by member.",
    )

    result = contracts.serialize_contract(created)

    assert result.current_status == ContractStatus.CANCELLED
    assert result.cancellation is not None
    assert result.cancellation.observation == ("Cancellation requested by member.")
    assert result.payment.id == created.payment.pk


def test_latest_status_uses_pk_as_tiebreaker(payload):
    created = formalize_contract(**payload)

    events = ContractStatusHistory.objects.filter(contract=created).order_by("pk")

    assert events.first().changed_at == events.last().changed_at

    result = contracts.serialize_contract(created)

    assert result.current_status == ContractStatus.ACTIVE


def test_serialize_contract_without_payment(contract):
    ContractStatusHistory.objects.create(
        contract=contract,
        status=ContractStatus.ACTIVE,
        changed_at=NOW,
    )

    with pytest.raises(ValidationError):
        contracts.serialize_contract(contract)


def test_serialize_contract_without_history(payload):
    created = formalize_contract(**payload)

    ContractStatusHistory.objects.filter(contract=created).delete()

    with pytest.raises(ValidationError):
        contracts.serialize_contract(created)


def test_serialization_does_not_modify_records(payload):
    created = formalize_contract(**payload)

    models = (Contract, ContractStatusHistory, Payment)

    before = [list(model.objects.order_by("pk").values()) for model in models]

    first = contracts.serialize_contract(created)
    second = contracts.serialize_contract(created)

    after = [list(model.objects.order_by("pk").values()) for model in models]

    assert first.model_dump() == second.model_dump()
    assert before == after
