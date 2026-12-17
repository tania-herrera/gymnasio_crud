"""Database integrity tests for US-07 and US-08."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from api.models.contract_status import ContractStatus
from api.models import (
    Company,
    Contract,
    ContractStatusHistory,
    InstalmentPlan,
    Member,
    Payment,
    Person,
    Venue,
)


pytestmark = pytest.mark.django_db


def create_contract():
    company = Company.objects.create(
        name="Contract Test Company",
        tax_id="B12345678",
    )
    venue = Venue.objects.create(
        company_id=company,
        name="Contract Test Venue",
    )
    user = User.objects.create_user(
        username="contract-member",
    )
    person = Person.objects.create(
        user=user,
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )
    member = Member.objects.create(
        person=person,
        venue=venue,
    )
    plan = InstalmentPlan.objects.create(
        name="Quarterly Plan",
        duration=3,
        price=Decimal("120.00"),
    )

    return Contract.objects.create(
        member=member,
        instalment_plan=plan,
        venue=venue,
        start_date=datetime(2026, 12, 16, 10, tzinfo=timezone.utc),
        end_date=datetime(2027, 3, 16, 10, tzinfo=timezone.utc),
    )


@pytest.fixture
def contract(db):
    return create_contract()


def test_valid_contract_is_persisted(contract):
    stored = Contract.objects.get(pk=contract.pk)

    assert stored.member_id == contract.member_id
    assert stored.venue_id == contract.venue_id
    assert stored.instalment_plan_id == contract.instalment_plan_id
    assert stored.start_date == contract.start_date
    assert stored.end_date == contract.end_date


@pytest.mark.parametrize("offset", [0, -1])
def test_invalid_contract_dates_are_rejected(contract, offset):
    with pytest.raises(IntegrityError), transaction.atomic():
        Contract.objects.filter(pk=contract.pk).update(
            end_date=contract.start_date + timedelta(days=offset)
        )

    contract.refresh_from_db()
    assert contract.end_date > contract.start_date


@pytest.mark.parametrize("status", ContractStatus.values)
def test_valid_history_status_is_persisted(contract, status):
    event = ContractStatusHistory.objects.create(
        contract=contract,
        status=status,
        changed_at=contract.start_date,
        observation=(
            "Cancellation requested" if status == ContractStatus.CANCELLED else ""
        ),
    )

    event.refresh_from_db()
    assert event.status == status


@pytest.mark.parametrize(
    "status",
    ["unknown", "ACTIVE", "cancelled "],
)
def test_invalid_history_status_is_rejected(contract, status):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContractStatusHistory.objects.create(
            contract=contract,
            status=status,
            changed_at=contract.start_date,
            observation="Test observation",
        )

    assert not ContractStatusHistory.objects.filter(contract=contract).exists()


def test_cancellation_requires_observation(contract):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContractStatusHistory.objects.create(
            contract=contract,
            status=ContractStatus.CANCELLED,
            changed_at=contract.start_date,
            observation="",
        )


def test_positive_payment_is_persisted(contract):
    payment = Payment.objects.create(
        contract=contract,
        amount=Decimal("120.00"),
        payment_date=contract.start_date,
    )

    payment.refresh_from_db()

    assert payment.amount == Decimal("120.00")
    assert contract.payment.pk == payment.pk


@pytest.mark.parametrize("amount", ["0.00", "-1.00"])
def test_non_positive_payment_is_rejected(contract, amount):
    with pytest.raises(IntegrityError), transaction.atomic():
        Payment.objects.create(
            contract=contract,
            amount=Decimal(amount),
            payment_date=contract.start_date,
        )

    assert not Payment.objects.filter(contract=contract).exists()


def test_second_payment_is_rejected(contract):
    Payment.objects.create(
        contract=contract,
        amount=Decimal("120.00"),
        payment_date=contract.start_date,
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Payment.objects.create(
            contract=contract,
            amount=Decimal("120.00"),
            payment_date=contract.start_date,
        )

    assert Payment.objects.filter(contract=contract).count() == 1


@pytest.mark.parametrize(
    "relation",
    ["member", "instalment_plan", "venue"],
)
def test_contract_protects_related_records(contract, relation):
    related = getattr(contract, relation)

    with pytest.raises(ProtectedError):
        related.delete()

    assert Contract.objects.filter(pk=contract.pk).exists()


def test_contract_is_detected_by_instalment_plan(contract):
    assert contract.instalment_plan.has_contracts() is True


def test_unused_plan_has_no_contracts():
    plan = InstalmentPlan.objects.create(
        name="Unused Plan",
        duration=1,
        price=Decimal("30.00"),
    )

    assert plan.has_contracts() is False
