"""Unit tests for the Django payment persistence adapter."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from api.repositories.payment_repository import DjangoPaymentStore
from api.services.payment_service import DuplicatePaymentError


class FakeQuerySet:
    def __init__(self, payment):
        self.payment = payment

    def first(self):
        return self.payment


class FakeManager:
    def __init__(self):
        self.payment = None
        self.lookup_calls = []
        self.create_calls = []

    def filter(self, **kwargs):
        self.lookup_calls.append(kwargs)
        return FakeQuerySet(self.payment)

    def get_or_create(self, *, contract_id, defaults):
        self.create_calls.append((contract_id, defaults))
        if self.payment is not None:
            return self.payment, False
        self.payment = SimpleNamespace(contract_id=contract_id, **defaults)
        return self.payment, True


class FakePaymentModel:
    objects = FakeManager()


@pytest.fixture
def fake_payment_model():
    """Return an isolated model double with a fresh manager for each test."""
    FakePaymentModel.objects = FakeManager()
    return FakePaymentModel


@pytest.fixture
def contract_factory():
    """Build a lightweight contract with a persisted identifier."""

    def create_contract(*, contract_id=15):
        return SimpleNamespace(pk=contract_id)

    return create_contract


def test_gets_payment_by_unique_contract_id(fake_payment_model):
    store = DjangoPaymentStore(fake_payment_model)

    result = store.get_by_contract_id(15)

    assert result is None
    assert fake_payment_model.objects.lookup_calls == [{"contract_id": 15}]


def test_creates_payment_using_contract_id_as_natural_key(
    fake_payment_model, contract_factory
):
    contract = contract_factory()
    payment_date = object()
    amount = Decimal("120.00")
    store = DjangoPaymentStore(fake_payment_model)

    result = store.create(
        contract=contract,
        amount=amount,
        payment_date=payment_date,
    )

    assert result.contract_id == contract.pk
    assert result.contract is contract
    assert result.amount == amount
    assert result.payment_date is payment_date
    assert fake_payment_model.objects.create_calls == [
        (
            contract.pk,
            {
                "contract": contract,
                "amount": amount,
                "payment_date": payment_date,
            },
        )
    ]


def test_duplicate_contract_payment_raises_specific_repository_error(
    fake_payment_model, contract_factory
):
    contract = contract_factory()
    fake_payment_model.objects.payment = SimpleNamespace(contract_id=contract.pk)
    store = DjangoPaymentStore(fake_payment_model)

    with pytest.raises(DuplicatePaymentError):
        store.create(
            contract=contract,
            amount=Decimal("120.00"),
            payment_date=object(),
        )
