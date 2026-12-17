"""Contract formalization service (US-07)."""

from calendar import monthrange
from collections.abc import Callable
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
import hashlib
import json
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

from api.models.contract_status import ContractStatus
from api.models import (
    Contract,
    ContractStatusHistory,
    InstalmentPlan,
    Member,
    Payment,
    Venue,
)
from api.repositories.contract_repository import (
    complete_idempotency_reservation,
    get_idempotency_record,
    has_overlap,
    reserve_idempotency_key,
)
from api.repositories.payment_repository import DjangoPaymentStore
from api.services.payment_service import register_payment


MADRID = ZoneInfo("Europe/Madrid")
IDEMPOTENCY_KEY_MAX_LENGTH = 255


def _local_datetime(value: datetime) -> datetime:
    """Require an aware datetime and convert it to Madrid time."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("A timezone-aware datetime is required.")

    return value.astimezone(MADRID)


def calculate_end_date(
    start_date: datetime,
    months: int,
) -> datetime:
    """Calculate the exclusive end using calendar months."""
    if isinstance(months, bool) or not isinstance(months, int) or months < 1:
        raise ValueError("Duration must be a positive integer.")

    start = _local_datetime(start_date)

    month_index = start.month - 1 + months

    year = start.year + month_index // 12
    month = month_index % 12 + 1

    last_day = monthrange(year, month)[1]
    day = min(start.day, last_day)

    return start.replace(
        year=year,
        month=month,
        day=day,
    )


def validate_start_date(
    start_date: datetime,
    formalization_date: datetime,
) -> None:
    """Reject starts before the local formalization day."""
    start = _local_datetime(start_date)
    formalization = _local_datetime(formalization_date)

    if start.date() < formalization.date():
        raise ValueError("Start date cannot precede the formalization day.")


def initial_paid_status(
    start_date: datetime,
    formalization_date: datetime,
) -> ContractStatus:
    """Determine the initial status after full payment."""
    validate_start_date(start_date, formalization_date)

    start = _local_datetime(start_date)
    formalization = _local_datetime(formalization_date)

    if start.date() > formalization.date():
        return ContractStatus.PENDING_START

    return ContractStatus.ACTIVE


class ContractReferenceError(LookupError):
    """A required contract reference does not exist."""


class PlanUnavailableError(ValueError):
    """The selected plan is unavailable for contracting."""


class ContractOverlapError(ValueError):
    """The requested period overlaps an existing contract."""


class InvalidIdempotencyKeyError(ValueError):
    """The Idempotency-Key header is empty or exceeds the allowed length."""


class IdempotencyConflictError(ValueError):
    """The Idempotency-Key was previously used with an incompatible payload."""


def hash_idempotency_key(raw_key: str | None) -> str | None:
    """Validate and hash an optional Idempotency-Key header (US-07 policy).

    Applies ``strip()``, rejects blank values or values longer than 255
    characters, preserves case, accents, internal spaces and Unicode form,
    and returns the lowercase 64-character UTF-8 SHA-256 hex digest.
    """
    if raw_key is None:
        return None

    cleaned = raw_key.strip()
    if not cleaned:
        raise InvalidIdempotencyKeyError("Idempotency-Key header cannot be blank.")
    if len(cleaned) > IDEMPOTENCY_KEY_MAX_LENGTH:
        raise InvalidIdempotencyKeyError("Idempotency-Key header is too long.")

    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def compute_contract_request_fingerprint(
    *,
    member_id: int,
    instalment_plan_id: int,
    venue_id: int,
    start_date: datetime,
    amount: Decimal,
) -> str:
    """Compute a deterministic SHA-256 fingerprint of the formalization request."""
    _local_datetime(start_date)
    utc_start = start_date.astimezone(dt_timezone.utc).isoformat()
    canonical_amount = format((Decimal(amount) + Decimal(0)).normalize(), "f")

    canonical = json.dumps(
        {
            "amount": canonical_amount,
            "instalment_plan_id": instalment_plan_id,
            "member_id": member_id,
            "start_date": utc_start,
            "venue_id": venue_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _resolve_existing_idempotency(record, request_fingerprint: str) -> dict:
    """Replay a confirmed response or raise conflict on fingerprint mismatch."""
    if record.request_fingerprint != request_fingerprint:
        raise IdempotencyConflictError(
            "Idempotency-Key has already been used with a different payload."
        )
    if record.contract_id is None or record.response is None:
        raise RuntimeError("Incomplete idempotency record.")
    return record.response


@transaction.atomic
def formalize_contract(
    *,
    member_id: int,
    instalment_plan_id: int,
    venue_id: int,
    start_date: datetime,
    amount,
    now: datetime | None = None,
) -> Contract:
    """Create a contract, its payment and status history atomically."""

    formalization_date = now if now is not None else timezone.now()

    validate_start_date(start_date, formalization_date)

    try:
        member = Member.objects.select_for_update().get(pk=member_id)
    except Member.DoesNotExist as exc:
        raise ContractReferenceError("Member not found.") from exc

    try:
        plan = InstalmentPlan.objects.select_for_update().get(pk=instalment_plan_id)
    except InstalmentPlan.DoesNotExist as exc:
        raise ContractReferenceError("Plan not found.") from exc

    try:
        venue = Venue.objects.get(pk=venue_id)
    except Venue.DoesNotExist as exc:
        raise ContractReferenceError("Venue not found.") from exc

    if not plan.status:
        raise PlanUnavailableError("The selected plan is unavailable.")

    start = _local_datetime(start_date)
    end = calculate_end_date(start, plan.duration)

    if has_overlap(
        member_id=member.pk,
        start_date=start,
        end_date=end,
    ):
        raise ContractOverlapError(
            "The requested period overlaps an existing contract."
        )

    contract = Contract.objects.create(
        member=member,
        instalment_plan=plan,
        venue=venue,
        start_date=start,
        end_date=end,
    )

    ContractStatusHistory.objects.create(
        contract=contract,
        status=ContractStatus.PENDING_PAYMENT,
        changed_at=formalization_date,
    )

    register_payment(
        contract=contract,
        current_status=ContractStatus.PENDING_PAYMENT,
        amount=amount,
        payment_date=formalization_date,
        payment_store=DjangoPaymentStore(Payment),
        now=formalization_date,
    )

    final_status = initial_paid_status(
        start,
        formalization_date,
    )

    ContractStatusHistory.objects.create(
        contract=contract,
        status=final_status,
        changed_at=formalization_date,
    )

    return contract


def formalize_contract_idempotent(
    *,
    registered_by,
    member_id: int,
    instalment_plan_id: int,
    venue_id: int,
    start_date: datetime,
    amount,
    serializer: Callable[[Contract], dict],
    idempotency_key: str | None = None,
    now: datetime | None = None,
    formalizer: Callable[..., Contract] = formalize_contract,
) -> dict:
    """Formalize a contract with optional transactional idempotency."""
    key_hash = hash_idempotency_key(idempotency_key)
    if key_hash is None:
        with transaction.atomic():
            contract = formalizer(
                member_id=member_id,
                instalment_plan_id=instalment_plan_id,
                venue_id=venue_id,
                start_date=start_date,
                amount=amount,
                now=now,
            )
            return serializer(contract)

    request_fingerprint = compute_contract_request_fingerprint(
        member_id=member_id,
        instalment_plan_id=instalment_plan_id,
        venue_id=venue_id,
        start_date=start_date,
        amount=amount,
    )

    existing = get_idempotency_record(
        registered_by_id=registered_by.pk,
        idempotency_key_hash=key_hash,
    )
    if existing is not None:
        return _resolve_existing_idempotency(existing, request_fingerprint)

    reserved = False
    try:
        with transaction.atomic():
            reservation = reserve_idempotency_key(
                registered_by=registered_by,
                idempotency_key_hash=key_hash,
                request_fingerprint=request_fingerprint,
            )
            reserved = True

            contract = formalizer(
                member_id=member_id,
                instalment_plan_id=instalment_plan_id,
                venue_id=venue_id,
                start_date=start_date,
                amount=amount,
                now=now,
            )

            response_payload = serializer(contract)
            complete_idempotency_reservation(
                reservation=reservation,
                contract=contract,
                response=response_payload,
            )
            return response_payload
    except IntegrityError:
        if reserved:
            raise

        existing = get_idempotency_record(
            registered_by_id=registered_by.pk,
            idempotency_key_hash=key_hash,
        )
        if existing is None:
            raise

        return _resolve_existing_idempotency(existing, request_fingerprint)
