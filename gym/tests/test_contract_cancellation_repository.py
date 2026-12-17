"""Unit tests for the Django ORM contract cancellation repository adapter."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.db import IntegrityError

from api.models.contract_status import ContractStatus
from api.repositories.contract_cancellation_repository import (
    DjangoContractCancellationStore,
)
from api.services.contract_cancellation_service import DuplicateCancellationError


class FakeQuerySet:
    def __init__(self, result, calls):
        self.result = result
        self.calls = calls

    def select_for_update(self):
        self.calls.append(("select_for_update",))
        return self

    def filter(self, **kwargs):
        self.calls.append(("filter", kwargs))
        return self

    def order_by(self, *fields):
        self.calls.append(("order_by", fields))
        return self

    def first(self):
        self.calls.append(("first",))
        return self.result


class FakeContractManager:
    def __init__(self, contract=None):
        self.contract = contract
        self.calls = []

    def select_for_update(self):
        qs = FakeQuerySet(self.contract, self.calls)
        return qs.select_for_update()

    def filter(self, **kwargs):
        qs = FakeQuerySet(self.contract, self.calls)
        return qs.filter(**kwargs)


class FakeHistoryManager:
    def __init__(self, latest_event=None, create_error=None):
        self.latest_event = latest_event
        self.create_error = create_error
        self.calls = []
        self.create_calls = []

    def filter(self, **kwargs):
        qs = FakeQuerySet(self.latest_event, self.calls)
        return qs.filter(**kwargs)

    def create(self, **kwargs):
        self.create_calls.append(kwargs)
        if self.create_error is not None:
            raise self.create_error
        return SimpleNamespace(pk=42, contract_id=kwargs["contract"].pk, **kwargs)


def test_locks_contract_row_with_select_for_update():
    contract = SimpleNamespace(pk=7)
    contract_model = SimpleNamespace(objects=FakeContractManager(contract=contract))
    history_model = SimpleNamespace(objects=FakeHistoryManager())
    store = DjangoContractCancellationStore(contract_model, history_model)

    result = store.get_contract_for_update(7)

    assert result is contract
    assert contract_model.objects.calls == [
        ("select_for_update",),
        ("filter", {"pk": 7}),
        ("first",),
    ]


def test_queries_latest_status_event_matching_us09_tie_break_order():
    latest = SimpleNamespace(pk=11, status=ContractStatus.ACTIVE)
    contract_model = SimpleNamespace(objects=FakeContractManager())
    history_model = SimpleNamespace(objects=FakeHistoryManager(latest_event=latest))
    store = DjangoContractCancellationStore(contract_model, history_model)

    result = store.get_latest_status_event(7)

    assert result is latest
    assert history_model.objects.calls == [
        ("filter", {"contract_id": 7}),
        ("order_by", ("-changed_at", "-pk")),
        ("first",),
    ]


def test_creates_cancelled_history_event_with_canonical_status():
    contract = SimpleNamespace(pk=7)
    changed_at = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    contract_model = SimpleNamespace(objects=FakeContractManager(contract=contract))
    history_model = SimpleNamespace(objects=FakeHistoryManager())
    store = DjangoContractCancellationStore(contract_model, history_model)

    with patch("api.repositories.contract_cancellation_repository.transaction.atomic"):
        event = store.create_cancellation_event(
            contract=contract,
            changed_at=changed_at,
            observation="Solicitud del socio",
        )

    assert event.status == ContractStatus.CANCELLED
    assert event.changed_at == changed_at
    assert event.observation == "Solicitud del socio"
    assert history_model.objects.create_calls == [
        {
            "contract": contract,
            "status": ContractStatus.CANCELLED,
            "changed_at": changed_at,
            "observation": "Solicitud del socio",
        }
    ]


def test_translates_duplicate_integrity_error_when_cancelled_already_exists():
    contract = SimpleNamespace(pk=7)
    existing_cancelled = SimpleNamespace(
        pk=12,
        contract_id=7,
        status=ContractStatus.CANCELLED,
        changed_at=datetime(2026, 12, 16, 11, 59, tzinfo=timezone.utc),
        observation="Solicitud del socio",
    )
    contract_model = SimpleNamespace(objects=FakeContractManager(contract=contract))
    history_model = SimpleNamespace(
        objects=FakeHistoryManager(
            latest_event=existing_cancelled,
            create_error=IntegrityError("duplicate cancellation"),
        )
    )
    store = DjangoContractCancellationStore(contract_model, history_model)

    with patch("api.repositories.contract_cancellation_repository.transaction.atomic"):
        with pytest.raises(DuplicateCancellationError):
            store.create_cancellation_event(
                contract=contract,
                changed_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
                observation="Solicitud del socio",
            )


def test_re_raises_unrelated_integrity_error_when_not_cancelled():
    contract = SimpleNamespace(pk=7)
    still_active = SimpleNamespace(
        pk=11,
        contract_id=7,
        status=ContractStatus.ACTIVE,
        changed_at=datetime(2026, 12, 16, 11, 0, tzinfo=timezone.utc),
        observation="",
    )
    contract_model = SimpleNamespace(objects=FakeContractManager(contract=contract))
    history_model = SimpleNamespace(
        objects=FakeHistoryManager(
            latest_event=still_active,
            create_error=IntegrityError("fk violation"),
        )
    )
    store = DjangoContractCancellationStore(contract_model, history_model)

    with patch("api.repositories.contract_cancellation_repository.transaction.atomic"):
        with pytest.raises(IntegrityError, match="fk violation"):
            store.create_cancellation_event(
                contract=contract,
                changed_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
                observation="Solicitud del socio",
            )
