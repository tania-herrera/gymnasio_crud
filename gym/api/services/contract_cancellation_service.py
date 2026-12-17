"""Application service for cancelling a formalized contract (US-21 / CT-05)."""

from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from api.models.contract_status import ContractStatus


class ContractCancellationError(Exception):
    """Base exception for contract cancellation domain errors."""


class InvalidCancellationDataError(ContractCancellationError):
    """Raised when cancellation input does not satisfy CT-05."""


class ContractNotFoundError(ContractCancellationError):
    """Raised when the target contract does not exist."""


class CancellationNotAllowedError(ContractCancellationError):
    """Raised when the contract state or validity period forbids cancellation."""


class CancellationConflictError(ContractCancellationError):
    """Raised when a retry conflicts with an already recorded cancellation."""


class ContractStateInconsistencyError(ContractCancellationError):
    """Raised when persisted contract data cannot represent a valid state."""

    def __init__(self, reason_code: str, message: str = "Inconsistent contract state"):
        super().__init__(message)
        self.reason_code = reason_code


class DuplicateCancellationError(Exception):
    """Repository signal that a concurrent transaction already cancelled the contract."""


class ContractRecord(Protocol):
    pk: int
    start_date: datetime
    end_date: datetime


class ContractStatusEventRecord(Protocol):
    pk: int
    contract_id: int
    status: str
    changed_at: datetime
    observation: str


class ContractCancellationStore(Protocol):
    """Transactional persistence boundary required by US-21."""

    def transaction(self) -> AbstractContextManager[None]:
        """Run lookup, validation and history insertion atomically."""
        ...

    def get_contract_for_update(self, contract_id: int) -> ContractRecord | None:
        """Fetch and lock the contract row inside the active transaction."""
        ...

    def get_latest_status_event(
        self, contract_id: int
    ) -> ContractStatusEventRecord | None:
        """Return the latest status-history event ordered by (-changed_at, -pk)."""
        ...

    def create_cancellation_event(
        self,
        *,
        contract: ContractRecord,
        changed_at: datetime,
        observation: str,
    ) -> ContractStatusEventRecord:
        """Insert a single cancelled status-history event for the contract."""
        ...


@dataclass(frozen=True)
class CancellationOutcome:
    """Result of cancelling a contract or replaying an equivalent cancellation."""

    contract: ContractRecord
    event: ContractStatusEventRecord
    created: bool


def _normalize_observation(value: object) -> str:
    if not isinstance(value, str):
        raise InvalidCancellationDataError("observation must be a non-empty string.")
    normalized = value.strip()
    if not normalized:
        raise InvalidCancellationDataError(
            "observation is required and cannot be blank."
        )
    return normalized


def _validate_contract_id(contract_id: object) -> int:
    if (
        isinstance(contract_id, bool)
        or not isinstance(contract_id, int)
        or contract_id <= 0
    ):
        raise InvalidCancellationDataError("contract_id must be a positive integer.")
    return contract_id


def _is_aware_datetime(value: object) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


def _resolve_existing_cancellation(
    contract: ContractRecord,
    event: ContractStatusEventRecord,
    *,
    normalized_observation: str,
) -> CancellationOutcome:
    if not _is_aware_datetime(getattr(event, "changed_at", None)):
        raise ContractStateInconsistencyError("invalid_cancelled_changed_at")

    stored_observation = getattr(event, "observation", None)
    if not isinstance(stored_observation, str) or not stored_observation.strip():
        raise ContractStateInconsistencyError("missing_cancelled_observation")

    if stored_observation.strip() == normalized_observation:
        return CancellationOutcome(contract=contract, event=event, created=False)

    raise CancellationConflictError(
        "Contract is already cancelled with a different observation."
    )


def cancel_contract(
    *,
    contract_id: int,
    observation: str,
    cancellation_store: ContractCancellationStore,
    now: datetime | None = None,
) -> CancellationOutcome:
    """Cancel a formalized contract by appending a cancelled status-history event.

    Rules enforced (CT-03 / CT-05):
    - Only contracts currently in ``pending_start`` or ``active`` and still
      within validity (``now < end_date``) can be cancelled.
    - ``pending_payment`` and ``expired`` contracts cannot be cancelled.
    - ``cancelled`` is terminal even after ``end_date``: an equivalent retry
      returns the original cancellation event unchanged; a retry with a
      different observation raises ``CancellationConflictError``.
    - No unsolicited ``expired`` history event is inserted when ``now >= end_date``;
      lifecycle expiration belongs to the contract lifecycle coordinator.
    """
    validated_id = _validate_contract_id(contract_id)
    normalized_observation = _normalize_observation(observation)
    current_time = now if now is not None else datetime.now(timezone.utc)
    if not _is_aware_datetime(current_time):
        raise InvalidCancellationDataError("now must be a timezone-aware datetime.")

    with cancellation_store.transaction():
        contract = cancellation_store.get_contract_for_update(validated_id)
        if contract is None:
            raise ContractNotFoundError("Contract not found.")

        latest_event = cancellation_store.get_latest_status_event(validated_id)
        if latest_event is None:
            raise ContractStateInconsistencyError("missing_status_history")

        latest_status = getattr(latest_event, "status", None)

        if latest_status == ContractStatus.CANCELLED:
            return _resolve_existing_cancellation(
                contract,
                latest_event,
                normalized_observation=normalized_observation,
            )

        if latest_status == ContractStatus.EXPIRED:
            raise CancellationNotAllowedError(
                "An expired contract cannot be cancelled."
            )

        if latest_status == ContractStatus.PENDING_PAYMENT:
            raise CancellationNotAllowedError(
                "A contract in pending_payment cannot be cancelled."
            )

        if latest_status not in (ContractStatus.PENDING_START, ContractStatus.ACTIVE):
            raise ContractStateInconsistencyError("invalid_contract_status")

        if not _is_aware_datetime(getattr(latest_event, "changed_at", None)):
            raise ContractStateInconsistencyError("invalid_history_changed_at")

        start_date = getattr(contract, "start_date", None)
        end_date = getattr(contract, "end_date", None)
        if (
            not _is_aware_datetime(start_date)
            or not _is_aware_datetime(end_date)
            or end_date <= start_date
        ):
            raise ContractStateInconsistencyError("invalid_contract_dates")

        if current_time >= end_date:
            raise CancellationNotAllowedError(
                "An expired contract cannot be cancelled."
            )

        try:
            event = cancellation_store.create_cancellation_event(
                contract=contract,
                changed_at=current_time,
                observation=normalized_observation,
            )
        except DuplicateCancellationError:
            existing = cancellation_store.get_latest_status_event(validated_id)
            if (
                existing is None
                or getattr(existing, "status", None) != ContractStatus.CANCELLED
            ):
                raise
            return _resolve_existing_cancellation(
                contract,
                existing,
                normalized_observation=normalized_observation,
            )

        return CancellationOutcome(contract=contract, event=event, created=True)
