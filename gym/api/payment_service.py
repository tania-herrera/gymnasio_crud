"""Application service for registering the one-time payment in US-08.

The service is intentionally independent from the HTTP layer and from the
Contract ORM model. US-07 must call it from its formalization transaction,
providing the current status read from CONTRACT_STATUS_HISTORY and a payment
store backed by the PAYMENT model.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Protocol


PENDING_PAYMENT = "pending_payment"


class PaymentRegistrationError(Exception):
    """Base exception for payment registration errors."""


class InvalidPaymentDataError(PaymentRegistrationError):
    """Raised when payment data does not satisfy CT-04."""


class PaymentNotAllowedError(PaymentRegistrationError):
    """Raised when the contract is not in the formalization payment step."""


class PaymentConflictError(PaymentRegistrationError):
    """Raised when a contract already has a different payment result."""


class DuplicatePaymentError(Exception):
    """Repository signal for the unique PAYMENT.contract_id constraint only.

    A Django repository adapter must raise this only when it has identified
    the unique constraint violation for PAYMENT.contract_id. Other
    IntegrityError instances must propagate unchanged.
    """


class PlanForPayment(Protocol):
    price: Decimal


class ContractForPayment(Protocol):
    pk: int
    instalment_plan: PlanForPayment


class PaymentRecord(Protocol):
    amount: Decimal
    payment_date: datetime


class PaymentStore(Protocol):
    """Persistence boundary required by the payment use case."""

    def get_by_contract_id(self, contract_id: int) -> PaymentRecord | None:
        """Return the payment for a contract, if one already exists."""
        ...

    def create(
        self,
        *,
        contract: ContractForPayment,
        amount: Decimal,
        payment_date: datetime,
    ) -> PaymentRecord:
        """Persist a payment; raise DuplicatePaymentError on the unique FK."""
        ...


def _validate_payment_date(payment_date: datetime, now: datetime) -> None:
    if not isinstance(payment_date, datetime):
        raise InvalidPaymentDataError("payment_date is required and must be a datetime.")

    if payment_date.utcoffset() is None or now.utcoffset() is None:
        raise InvalidPaymentDataError("payment_date and now must be timezone-aware.")

    if payment_date > now:
        raise InvalidPaymentDataError("payment_date cannot be in the future.")


def _get_plan_amount(contract: ContractForPayment) -> Decimal:
    try:
        amount = Decimal(contract.instalment_plan.price)
    except (AttributeError, TypeError, ValueError) as exc:
        raise InvalidPaymentDataError(
            "The contract must reference an instalment plan with a valid price."
        ) from exc

    if not amount.is_finite() or amount <= Decimal("0"):
        raise InvalidPaymentDataError("The plan price must be greater than zero.")

    if amount.as_tuple().exponent < -2:
        raise InvalidPaymentDataError("The plan price cannot have more than two decimal places.")

    return amount


def _same_payment(
    existing: PaymentRecord,
    *,
    amount: Decimal,
    payment_date: datetime,
) -> bool:
    return Decimal(existing.amount) == amount and existing.payment_date == payment_date


def _resolve_existing_payment(
    existing: PaymentRecord,
    *,
    amount: Decimal,
    payment_date: datetime,
) -> PaymentRecord:
    if _same_payment(existing, amount=amount, payment_date=payment_date):
        return existing

    raise PaymentConflictError(
        "A payment already exists for this contract with different data."
    )


def register_payment(
    *,
    contract: ContractForPayment,
    current_status: str,
    payment_date: datetime,
    payment_store: PaymentStore,
    now: datetime | None = None,
) -> PaymentRecord:
    """Register or return the unique full payment for a contract.

    The amount is derived from the associated plan; callers cannot choose a
    partial or arbitrary amount. Equivalent retries return the existing row.
    The function does not create status-history events or change contract
    status: those actions belong to US-07 and its enclosing transaction.
    """
    current_time = now or datetime.now(timezone.utc)
    _validate_payment_date(payment_date, current_time)
    amount = _get_plan_amount(contract)

    contract_id = getattr(contract, "pk", None)
    if not isinstance(contract_id, int) or contract_id <= 0:
        raise InvalidPaymentDataError("The contract must have a persisted identifier.")

    # Check first so a successful retry remains idempotent even after US-07
    # has moved the contract out of pending_payment.
    existing = payment_store.get_by_contract_id(contract_id)
    if existing is not None:
        return _resolve_existing_payment(
            existing,
            amount=amount,
            payment_date=payment_date,
        )

    if current_status != PENDING_PAYMENT:
        raise PaymentNotAllowedError(
            "A payment can only be registered during formalization while the "
            "contract status is pending_payment."
        )

    try:
        return payment_store.create(
            contract=contract,
            amount=amount,
            payment_date=payment_date,
        )
    except DuplicatePaymentError:
        # Protect the race between the initial read and the unique DB insert.
        existing = payment_store.get_by_contract_id(contract_id)
        if existing is None:
            raise
        return _resolve_existing_payment(
            existing,
            amount=amount,
            payment_date=payment_date,
        )
