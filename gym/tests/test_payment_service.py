"""Unit tests for US-08 payment registration rules (CT-04)."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from api.payment_service import (
    DuplicatePaymentError,
    InvalidPaymentDataError,
    PaymentConflictError,
    PaymentNotAllowedError,
    register_payment,
)


@dataclass
class FakePayment:
    contract_id: int
    amount: Decimal
    payment_date: datetime


class FakePaymentStore:
    def __init__(self, existing=None, duplicate_on_create=False):
        self.existing = existing
        self.duplicate_on_create = duplicate_on_create
        self.create_calls = []

    def get_by_contract_id(self, contract_id):
        if self.existing and self.existing.contract_id == contract_id:
            return self.existing
        return None

    def create(self, *, contract, amount, payment_date):
        self.create_calls.append(
            {"contract": contract, "amount": amount, "payment_date": payment_date}
        )
        if self.duplicate_on_create:
            raise DuplicatePaymentError
        self.existing = FakePayment(contract.pk, amount, payment_date)
        return self.existing


def make_contract(price="120.00", contract_id=10):
    return SimpleNamespace(
        pk=contract_id,
        instalment_plan=SimpleNamespace(price=Decimal(price)),
    )


@pytest.fixture
def clock():
    return datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def payment_date(clock):
    return clock - timedelta(minutes=5)


def register(
    store,
    *,
    clock,
    payment_date,
    contract=None,
    amount="120.00",
    status="pending_payment",
):
    return register_payment(
        contract=contract or make_contract(),
        current_status=status,
        amount=amount,
        payment_date=payment_date,
        payment_store=store,
        now=clock,
    )


def test_registers_full_plan_price(clock, payment_date):
    store = FakePaymentStore()

    result = register(store, clock=clock, payment_date=payment_date)

    assert result.amount == Decimal("120.00")
    assert result.payment_date == payment_date
    assert len(store.create_calls) == 1


def test_rejects_amount_different_from_full_plan_price(clock, payment_date):
    store = FakePaymentStore()

    with pytest.raises(InvalidPaymentDataError, match="full price"):
        register(store, clock=clock, payment_date=payment_date, amount="60.00")

    assert store.create_calls == []


@pytest.mark.parametrize("amount", ["0", "-1", "12.345", "NaN", "Infinity", "invalid"])
def test_rejects_invalid_payment_amount(amount, clock, payment_date):
    store = FakePaymentStore()

    with pytest.raises(InvalidPaymentDataError):
        register(store, clock=clock, payment_date=payment_date, amount=amount)

    assert store.create_calls == []


def test_equivalent_retry_returns_existing_payment_after_status_transition(
    clock, payment_date
):
    contract = make_contract()
    existing = FakePayment(contract.pk, Decimal("120.00"), payment_date)
    store = FakePaymentStore(existing=existing)

    result = register(
        store,
        clock=clock,
        payment_date=clock,
        contract=contract,
        status="active",
    )

    assert result is existing
    assert store.create_calls == []


def test_incompatible_retry_returns_conflict_and_preserves_original(
    clock, payment_date
):
    contract = make_contract()
    existing = FakePayment(contract.pk, Decimal("120.00"), payment_date)
    store = FakePaymentStore(existing=existing)

    with pytest.raises(PaymentConflictError):
        register(
            store,
            clock=clock,
            payment_date=payment_date - timedelta(minutes=1),
            contract=contract,
            amount="100.00",
        )

    assert store.existing is existing
    assert store.create_calls == []


@pytest.mark.parametrize("status", ["pending_start", "active", "expired", "cancelled"])
def test_rejects_new_payment_outside_pending_payment(status, clock, payment_date):
    store = FakePaymentStore()

    with pytest.raises(PaymentNotAllowedError):
        register(store, clock=clock, payment_date=payment_date, status=status)

    assert store.create_calls == []


def test_rejects_future_payment_date(clock):
    store = FakePaymentStore()

    with pytest.raises(InvalidPaymentDataError, match="future"):
        register(store, clock=clock, payment_date=clock + timedelta(seconds=1))

    assert store.create_calls == []


def test_rejects_missing_payment_date(clock):
    with pytest.raises(InvalidPaymentDataError, match="required"):
        register_payment(
            contract=make_contract(),
            current_status="pending_payment",
            amount=Decimal("120.00"),
            payment_date=None,
            payment_store=FakePaymentStore(),
            now=clock,
        )


def test_rejects_naive_payment_date(clock):
    with pytest.raises(InvalidPaymentDataError, match="timezone-aware"):
        register(
            FakePaymentStore(),
            clock=clock,
            payment_date=datetime(2026, 12, 14, 11, 0),
        )


def test_rejects_non_positive_plan_price(clock, payment_date):
    store = FakePaymentStore()

    with pytest.raises(InvalidPaymentDataError, match="greater than zero"):
        register(
            store,
            clock=clock,
            payment_date=payment_date,
            contract=make_contract(price="0.00"),
        )

    assert store.create_calls == []


def test_handles_concurrent_duplicate_by_returning_matching_existing_payment(
    clock, payment_date
):
    contract = make_contract()
    existing = FakePayment(contract.pk, Decimal("120.00"), payment_date)
    store = FakePaymentStore()

    def create_then_duplicate(*, contract, amount, payment_date):
        store.existing = existing
        raise DuplicatePaymentError

    store.create = create_then_duplicate

    result = register(
        store,
        clock=clock,
        payment_date=payment_date,
        contract=contract,
    )

    assert result is existing


def test_duplicate_with_different_amount_returns_conflict_after_race(
    clock, payment_date
):
    contract = make_contract()
    existing = FakePayment(contract.pk, Decimal("100.00"), payment_date)
    store = FakePaymentStore()

    def create_then_duplicate(*, contract, amount, payment_date):
        store.existing = existing
        raise DuplicatePaymentError

    store.create = create_then_duplicate

    with pytest.raises(PaymentConflictError):
        register(
            store,
            clock=clock,
            payment_date=payment_date,
            contract=contract,
        )


def test_rejects_unpersisted_contract_id(clock, payment_date):
    store = FakePaymentStore()

    with pytest.raises(InvalidPaymentDataError, match="persisted identifier"):
        register(
            store,
            clock=clock,
            payment_date=payment_date,
            contract=make_contract(contract_id=None),
        )


def test_does_not_hide_unrelated_repository_errors(clock, payment_date):
    class BrokenStore(FakePaymentStore):
        def create(self, *, contract, amount, payment_date):
            raise RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        register(BrokenStore(), clock=clock, payment_date=payment_date)
