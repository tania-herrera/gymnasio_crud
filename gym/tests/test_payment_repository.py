"""Unit tests for the Django payment persistence adapter."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from api.payment_repository import DjangoPaymentStore
from api.payment_service import DuplicatePaymentError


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


@pytest.fixture(autouse=True)
def reset_manager():
    FakePaymentModel.objects = FakeManager()


def test_gets_payment_by_unique_contract_id():
    store = DjangoPaymentStore(FakePaymentModel)

    result = store.get_by_contract_id(15)

    assert result is None
    assert FakePaymentModel.objects.lookup_calls == [{"contract_id": 15}]


def test_creates_payment_using_contract_id_as_natural_key():
    contract = SimpleNamespace(pk=15)
    store = DjangoPaymentStore(FakePaymentModel)

    result = store.create(
        contract=contract,
        amount=Decimal("120.00"),
        payment_date=object(),
    )

    assert result.contract_id == 15
    assert result.contract is contract
    assert result.amount == Decimal("120.00")
    assert FakePaymentModel.objects.create_calls[0][0] == 15


def test_duplicate_contract_payment_raises_specific_repository_error():
    contract = SimpleNamespace(pk=15)
    manager = FakePaymentModel.objects
    manager.payment = SimpleNamespace(contract_id=15)
    store = DjangoPaymentStore(FakePaymentModel)

    with pytest.raises(DuplicatePaymentError):
        store.create(
            contract=contract,
            amount=Decimal("120.00"),
            payment_date=object(),
        )
