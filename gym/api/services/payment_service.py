"""Application service for registering the one-time payment in US-08."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Protocol

from api.models.contract_status import ContractStatus


class PaymentRegistrationError(Exception):
    """Base exception for payment registration errors."""


class InvalidPaymentDataError(PaymentRegistrationError):
    """Raised when payment data does not satisfy CT-04."""


class PaymentNotAllowedError(PaymentRegistrationError):
    """Raised when the contract is not in the formalization payment step."""


class PaymentConflictError(PaymentRegistrationError):
    """Raised when a contract already has a different payment result."""


class DuplicatePaymentError(Exception):
    """Repository signal that a payment already exists for the contract.

    The service re-reads that payment and decides whether the retry is
    equivalent or conflicts with the previously confirmed result.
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
        """Persist a payment; signal an existing unique contract payment."""
        ...


def _to_decimal(value: object, *, field_name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        message = f"{field_name} must be a valid decimal amount."
        raise InvalidPaymentDataError(message) from exc

    if not result.is_finite():
        raise InvalidPaymentDataError(f"{field_name} must be a finite decimal amount.")
    if result <= Decimal("0"):
        raise InvalidPaymentDataError(f"{field_name} must be greater than zero.")
    if result.as_tuple().exponent < -2:
        raise InvalidPaymentDataError(
            f"{field_name} cannot have more than two decimal places."
        )
    return result


def _validate_payment_date(payment_date: datetime, now: datetime) -> None:
    if not isinstance(payment_date, datetime):
        message = "payment_date is required and must be a datetime."
        raise InvalidPaymentDataError(message)

    if payment_date.utcoffset() is None or now.utcoffset() is None:
        raise InvalidPaymentDataError("payment_date and now must be timezone-aware.")

    if payment_date > now:
        raise InvalidPaymentDataError("payment_date cannot be in the future.")


def _get_plan_amount(contract: ContractForPayment) -> Decimal:
    try:
        raw_amount = contract.instalment_plan.price
    except AttributeError as exc:
        raise InvalidPaymentDataError(
            "The contract must reference an instalment plan with a valid price."
        ) from exc
    return _to_decimal(raw_amount, field_name="plan price")


def _resolve_existing_payment(
    existing: PaymentRecord,
    *,
    amount: Decimal,
) -> PaymentRecord:
    # payment_date is assigned by the server at confirmation time, so a retry
    # can arrive later with a different generated timestamp. The request's
    # business payload is the amount; an equal amount returns the original row.
    if _to_decimal(existing.amount, field_name="stored payment amount") == amount:
        return existing

    raise PaymentConflictError(
        "A payment already exists for this contract with different data."
    )


def register_payment(
    *,
    contract: ContractForPayment,
    current_status: str,
    amount: Decimal,
    payment_date: datetime,
    payment_store: PaymentStore,
    now: datetime | None = None,
) -> PaymentRecord:
    """Register or return the unique full payment for a contract.

    The caller supplies the amount from the formalization request. It must
    equal the full price of the associated plan; partial or arbitrary amounts
    are rejected. The service does not create status-history events or change
    contract status: those actions belong to US-07 and its transaction.
    """
    current_time = now or datetime.now(timezone.utc)
    _validate_payment_date(payment_date, current_time)
    requested_amount = _to_decimal(amount, field_name="amount")

    contract_id = getattr(contract, "pk", None)
    if (
        isinstance(contract_id, bool)
        or not isinstance(contract_id, int)
        or contract_id <= 0
    ):
        raise InvalidPaymentDataError("The contract must have a persisted identifier.")

    # Check first so a successful retry remains idempotent after US-07 has
    # moved the contract out of pending_payment.
    existing = payment_store.get_by_contract_id(contract_id)
    if existing is not None:
        return _resolve_existing_payment(existing, amount=requested_amount)

    plan_amount = _get_plan_amount(contract)
    if requested_amount != plan_amount:
        raise InvalidPaymentDataError(
            "amount must match the full price of the contract's instalment plan."
        )

    if current_status != ContractStatus.PENDING_PAYMENT:
        raise PaymentNotAllowedError(
            "A payment can only be registered during formalization while the "
            "contract status is pending_payment."
        )

    try:
        return payment_store.create(
            contract=contract,
            amount=plan_amount,
            payment_date=payment_date,
        )
    except DuplicatePaymentError:
        # Protect the race between the initial read and the unique DB insert.
        existing = payment_store.get_by_contract_id(contract_id)
        if existing is None:
            raise
        return _resolve_existing_payment(existing, amount=requested_amount)
