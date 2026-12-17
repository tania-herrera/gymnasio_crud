"""Unit tests for US-21 contract cancellation domain rules (CT-03 / CT-05)."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from api.models.contract_status import ContractStatus
from api.services.contract_cancellation_service import (
    CancellationConflictError,
    CancellationNotAllowedError,
    ContractNotFoundError,
    ContractStateInconsistencyError,
    DuplicateCancellationError,
    InvalidCancellationDataError,
    cancel_contract,
)


@dataclass
class FakeStatusEvent:
    pk: int
    contract_id: int
    status: str
    changed_at: datetime
    observation: str = ""


class FakeCancellationStore:
    """In-memory transactional store double isolating the US-21 service."""

    def __init__(
        self,
        *,
        contracts=None,
        events_by_contract=None,
        duplicate_event_on_create=None,
        create_error=None,
    ):
        self.contracts = dict(contracts or {})
        self.events_by_contract = {
            cid: list(events) for cid, events in (events_by_contract or {}).items()
        }
        self.duplicate_event_on_create = duplicate_event_on_create
        self.create_error = create_error
        self.in_transaction = False
        self.transaction_entries = 0
        self.transaction_rollbacks = 0
        self.create_calls = []

    @contextmanager
    def transaction(self):
        self.transaction_entries += 1
        self.in_transaction = True
        snapshot = {cid: list(evts) for cid, evts in self.events_by_contract.items()}
        try:
            yield
        except Exception:
            self.events_by_contract = snapshot
            self.transaction_rollbacks += 1
            raise
        finally:
            self.in_transaction = False

    def get_contract_for_update(self, contract_id: int):
        assert self.in_transaction, "Contract lookup must happen inside a transaction."
        return self.contracts.get(contract_id)

    def get_latest_status_event(self, contract_id: int):
        assert self.in_transaction, "History lookup must happen inside a transaction."
        events = self.events_by_contract.get(contract_id, [])
        if not events:
            return None
        return max(events, key=lambda event: (event.changed_at, event.pk))

    def create_cancellation_event(self, *, contract, changed_at, observation):
        assert self.in_transaction, "Event creation must happen inside a transaction."
        self.create_calls.append(
            {
                "contract": contract,
                "changed_at": changed_at,
                "observation": observation,
            }
        )
        if self.create_error is not None:
            raise self.create_error
        if self.duplicate_event_on_create is not None:
            self.events_by_contract.setdefault(contract.pk, []).append(
                self.duplicate_event_on_create
            )
            raise DuplicateCancellationError("Contract already cancelled.")
        events = self.events_by_contract.setdefault(contract.pk, [])
        next_pk = max((event.pk for event in events), default=0) + 1
        event = FakeStatusEvent(
            pk=next_pk,
            contract_id=contract.pk,
            status=ContractStatus.CANCELLED,
            changed_at=changed_at,
            observation=observation,
        )
        events.append(event)
        return event


@pytest.fixture
def clock():
    return datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def contract_factory(clock):
    def build(
        *,
        contract_id=10,
        start_date=None,
        end_date=None,
    ):
        return SimpleNamespace(
            pk=contract_id,
            member_id=3,
            instalment_plan_id=2,
            venue_id=1,
            start_date=start_date or (clock - timedelta(days=5)),
            end_date=end_date or (clock + timedelta(days=25)),
        )

    return build


def _store_with(contract, *events, **kwargs):
    return FakeCancellationStore(
        contracts={contract.pk: contract},
        events_by_contract={contract.pk: list(events)},
        **kwargs,
    )


@pytest.mark.parametrize(
    "initial_status",
    [ContractStatus.PENDING_START, ContractStatus.ACTIVE],
)
def test_cancels_formalized_contract_in_allowed_states(
    initial_status, contract_factory, clock
):
    start_date = (
        clock + timedelta(days=3)
        if initial_status == ContractStatus.PENDING_START
        else clock - timedelta(days=3)
    )
    contract = contract_factory(
        start_date=start_date,
        end_date=start_date + timedelta(days=30),
    )
    prior_event = FakeStatusEvent(
        pk=1,
        contract_id=contract.pk,
        status=initial_status,
        changed_at=clock - timedelta(hours=2),
    )
    store = _store_with(contract, prior_event)

    outcome = cancel_contract(
        contract_id=contract.pk,
        observation="  Solicitud del socio  ",
        cancellation_store=store,
        now=clock,
    )

    assert outcome.created is True
    assert outcome.contract is contract
    assert outcome.event.status == ContractStatus.CANCELLED
    assert outcome.event.changed_at == clock
    assert outcome.event.observation == "Solicitud del socio"
    assert len(store.events_by_contract[contract.pk]) == 2
    assert store.events_by_contract[contract.pk][0] is prior_event


def test_cancels_one_microsecond_before_end_date(contract_factory, clock):
    contract = contract_factory(
        start_date=clock - timedelta(days=30),
        end_date=clock + timedelta(microseconds=1),
    )
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.ACTIVE,
            changed_at=clock - timedelta(days=30),
        ),
    )

    outcome = cancel_contract(
        contract_id=contract.pk,
        observation="Cambio de plan",
        cancellation_store=store,
        now=clock,
    )

    assert outcome.created is True
    assert outcome.event.status == ContractStatus.CANCELLED


def test_rejects_nonexistent_contract(clock):
    store = FakeCancellationStore()

    with pytest.raises(ContractNotFoundError):
        cancel_contract(
            contract_id=999,
            observation="Error administrativo",
            cancellation_store=store,
            now=clock,
        )

    assert store.create_calls == []


@pytest.mark.parametrize(
    "status",
    [ContractStatus.PENDING_PAYMENT, ContractStatus.EXPIRED],
)
def test_rejects_disallowed_status_without_writing_history(
    status, contract_factory, clock
):
    contract = contract_factory()
    prior_event = FakeStatusEvent(
        pk=1,
        contract_id=contract.pk,
        status=status,
        changed_at=clock - timedelta(hours=1),
    )
    store = _store_with(contract, prior_event)

    with pytest.raises(CancellationNotAllowedError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Solicitud del socio",
            cancellation_store=store,
            now=clock,
        )

    assert store.create_calls == []
    assert store.events_by_contract[contract.pk] == [prior_event]


@pytest.mark.parametrize(
    "recorded_status",
    [ContractStatus.PENDING_START, ContractStatus.ACTIVE],
)
@pytest.mark.parametrize("delta", [timedelta(0), timedelta(seconds=1)])
def test_rejects_contract_past_exclusive_end_date_without_mutating_history(
    recorded_status, delta, contract_factory, clock
):
    end_date = clock - delta
    contract = contract_factory(
        start_date=end_date - timedelta(days=30),
        end_date=end_date,
    )
    prior_event = FakeStatusEvent(
        pk=1,
        contract_id=contract.pk,
        status=recorded_status,
        changed_at=end_date - timedelta(days=30),
    )
    store = _store_with(contract, prior_event)

    with pytest.raises(CancellationNotAllowedError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Solicitud tardia",
            cancellation_store=store,
            now=clock,
        )

    assert store.create_calls == []
    assert store.events_by_contract[contract.pk] == [prior_event]


def test_idempotent_retry_returns_original_cancellation_even_after_end_date(
    contract_factory, clock
):
    # Contract end_date has already passed, but cancelled is terminal (CT-03 / CT-05).
    contract = contract_factory(
        start_date=clock - timedelta(days=40),
        end_date=clock - timedelta(days=5),
    )
    original_changed_at = clock - timedelta(days=10)
    original_event = FakeStatusEvent(
        pk=2,
        contract_id=contract.pk,
        status=ContractStatus.CANCELLED,
        changed_at=original_changed_at,
        observation="Solicitud del socio",
    )
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.ACTIVE,
            changed_at=clock - timedelta(days=40),
        ),
        original_event,
    )

    outcome = cancel_contract(
        contract_id=contract.pk,
        observation="  Solicitud del socio  ",
        cancellation_store=store,
        now=clock,
    )

    assert outcome.created is False
    assert outcome.event is original_event
    assert outcome.event.changed_at == original_changed_at
    assert outcome.event.observation == "Solicitud del socio"
    assert store.create_calls == []


def test_incompatible_retry_raises_conflict_and_preserves_original_event(
    contract_factory, clock
):
    contract = contract_factory(
        start_date=clock - timedelta(days=40),
        end_date=clock - timedelta(days=5),
    )
    original_changed_at = clock - timedelta(days=10)
    original_event = FakeStatusEvent(
        pk=2,
        contract_id=contract.pk,
        status=ContractStatus.CANCELLED,
        changed_at=original_changed_at,
        observation="Solicitud del socio",
    )
    store = _store_with(contract, original_event)

    with pytest.raises(CancellationConflictError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Error administrativo",
            cancellation_store=store,
            now=clock,
        )

    assert store.create_calls == []
    assert store.events_by_contract[contract.pk] == [original_event]
    assert original_event.changed_at == original_changed_at
    assert original_event.observation == "Solicitud del socio"


@pytest.mark.parametrize("observation", [None, "", "   ", "\t\n", 123])
def test_rejects_invalid_observation(observation, contract_factory, clock):
    contract = contract_factory()
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.ACTIVE,
            changed_at=clock - timedelta(hours=1),
        ),
    )

    with pytest.raises(InvalidCancellationDataError):
        cancel_contract(
            contract_id=contract.pk,
            observation=observation,
            cancellation_store=store,
            now=clock,
        )

    assert store.transaction_entries == 0


@pytest.mark.parametrize("contract_id", [0, -1, True, False, "10", None])
def test_rejects_invalid_contract_id(contract_id, clock):
    store = FakeCancellationStore()

    with pytest.raises(InvalidCancellationDataError):
        cancel_contract(
            contract_id=contract_id,
            observation="Motivo valido",
            cancellation_store=store,
            now=clock,
        )

    assert store.transaction_entries == 0


def test_rejects_naive_clock(contract_factory):
    contract = contract_factory()
    store = _store_with(contract)

    with pytest.raises(InvalidCancellationDataError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Motivo valido",
            cancellation_store=store,
            now=datetime(2026, 12, 16, 12, 0),
        )


def test_concurrent_duplicate_signal_resolves_equivalently(contract_factory, clock):
    contract = contract_factory()
    winner_event = FakeStatusEvent(
        pk=2,
        contract_id=contract.pk,
        status=ContractStatus.CANCELLED,
        changed_at=clock - timedelta(seconds=1),
        observation="Solicitud del socio",
    )
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.ACTIVE,
            changed_at=clock - timedelta(days=1),
        ),
        duplicate_event_on_create=winner_event,
    )

    outcome = cancel_contract(
        contract_id=contract.pk,
        observation="Solicitud del socio",
        cancellation_store=store,
        now=clock,
    )

    assert outcome.created is False
    assert outcome.event is winner_event


def test_concurrent_duplicate_signal_conflicts_on_different_observation(
    contract_factory, clock
):
    contract = contract_factory()
    winner_event = FakeStatusEvent(
        pk=2,
        contract_id=contract.pk,
        status=ContractStatus.CANCELLED,
        changed_at=clock - timedelta(seconds=1),
        observation="Solicitud del socio",
    )
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.ACTIVE,
            changed_at=clock - timedelta(days=1),
        ),
        duplicate_event_on_create=winner_event,
    )

    with pytest.raises(CancellationConflictError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Contratacion duplicada",
            cancellation_store=store,
            now=clock,
        )


def test_persistence_error_rolls_back_transaction(contract_factory, clock):
    contract = contract_factory()
    prior_event = FakeStatusEvent(
        pk=1,
        contract_id=contract.pk,
        status=ContractStatus.ACTIVE,
        changed_at=clock - timedelta(days=1),
    )
    store = _store_with(
        contract,
        prior_event,
        create_error=RuntimeError("db write failed"),
    )

    with pytest.raises(RuntimeError, match="db write failed"):
        cancel_contract(
            contract_id=contract.pk,
            observation="Solicitud del socio",
            cancellation_store=store,
            now=clock,
        )

    assert store.transaction_rollbacks == 1
    assert store.events_by_contract[contract.pk] == [prior_event]


def test_empty_history_raises_inconsistency_error(contract_factory, clock):
    contract = contract_factory()
    store = _store_with(contract)

    with pytest.raises(ContractStateInconsistencyError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Motivo valido",
            cancellation_store=store,
            now=clock,
        )


@pytest.mark.parametrize("bad_status", ["ACTIVE", "unknown", "", None])
def test_unknown_latest_status_raises_inconsistency_error(
    bad_status, contract_factory, clock
):
    contract = contract_factory()
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=bad_status,
            changed_at=clock - timedelta(hours=1),
        ),
    )

    with pytest.raises(ContractStateInconsistencyError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Motivo valido",
            cancellation_store=store,
            now=clock,
        )


def test_stored_cancelled_event_without_observation_raises_inconsistency(
    contract_factory, clock
):
    contract = contract_factory()
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.CANCELLED,
            changed_at=clock - timedelta(hours=1),
            observation="   ",
        ),
    )

    with pytest.raises(ContractStateInconsistencyError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Motivo valido",
            cancellation_store=store,
            now=clock,
        )


def test_invalid_contract_dates_raise_inconsistency(contract_factory, clock):
    contract = contract_factory(
        start_date=clock + timedelta(days=10),
        end_date=clock + timedelta(days=5),
    )
    store = _store_with(
        contract,
        FakeStatusEvent(
            pk=1,
            contract_id=contract.pk,
            status=ContractStatus.PENDING_START,
            changed_at=clock - timedelta(hours=1),
        ),
    )

    with pytest.raises(ContractStateInconsistencyError):
        cancel_contract(
            contract_id=contract.pk,
            observation="Motivo valido",
            cancellation_store=store,
            now=clock,
        )
