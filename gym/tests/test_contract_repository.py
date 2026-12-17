"""Contract repository tests for US-07."""

from datetime import timedelta

import pytest

from api.models.contract_status import ContractStatus
from api.models import ContractStatusHistory
from api.repositories import contract_repository
from tests.test_contract_integrity import create_contract


pytestmark = pytest.mark.django_db


@pytest.fixture
def contract(db):
    return create_contract()


def add_status(contract, status, changed_at=None):
    return ContractStatusHistory.objects.create(
        contract=contract,
        status=status,
        changed_at=changed_at or contract.start_date,
        observation=(
            "Cancellation requested" if status == ContractStatus.CANCELLED else ""
        ),
    )


@pytest.mark.parametrize(
    "start_offset, end_offset",
    [
        (-10, 10),
        (10, 20),
        (10, 100),
        (-10, 100),
        (0, 90),
    ],
)
def test_overlapping_periods_are_detected(contract, start_offset, end_offset):
    add_status(contract, ContractStatus.ACTIVE)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date + timedelta(days=start_offset),
            end_date=contract.start_date + timedelta(days=end_offset),
        )
        is True
    )


def test_consecutive_period_after_is_allowed(contract):
    add_status(contract, ContractStatus.ACTIVE)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.end_date,
            end_date=contract.end_date + timedelta(days=30),
        )
        is False
    )


def test_consecutive_period_before_is_allowed(contract):
    add_status(contract, ContractStatus.ACTIVE)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date - timedelta(days=30),
            end_date=contract.start_date,
        )
        is False
    )


@pytest.mark.parametrize(
    "status",
    [
        ContractStatus.PENDING_PAYMENT,
        ContractStatus.PENDING_START,
        ContractStatus.ACTIVE,
        ContractStatus.EXPIRED,
    ],
)
def test_non_cancelled_contracts_prevent_overlap(contract, status):
    add_status(contract, status)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )
        is True
    )


def test_cancelled_contract_allows_overlap(contract):
    add_status(contract, ContractStatus.ACTIVE)
    add_status(
        contract,
        ContractStatus.CANCELLED,
        contract.start_date + timedelta(days=1),
    )

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )
        is False
    )


def test_latest_status_uses_pk_when_dates_match(contract):
    add_status(contract, ContractStatus.ACTIVE)
    add_status(contract, ContractStatus.CANCELLED)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )
        is False
    )


def test_contract_without_history_prevents_overlap(contract):
    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )
        is True
    )


def test_other_member_contract_does_not_prevent_overlap(contract):
    add_status(contract, ContractStatus.ACTIVE)

    assert (
        contract_repository.has_overlap(
            member_id=contract.member_id + 1,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )
        is False
    )
