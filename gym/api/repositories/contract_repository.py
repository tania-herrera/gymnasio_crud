"""Contract persistence operations (US-07)."""

from datetime import datetime

from django.db.models import OuterRef, Q, Subquery

from api.models.contract_status import ContractStatus
from api.models import Contract, ContractIdempotency, ContractStatusHistory


def has_overlap(
    *,
    member_id: int,
    start_date: datetime,
    end_date: datetime,
) -> bool:
    """Check for overlapping non-cancelled contracts."""

    latest_status = (
        ContractStatusHistory.objects.filter(contract_id=OuterRef("pk"))
        .order_by("-changed_at", "-pk")
        .values("status")[:1]
    )

    return (
        Contract.objects.filter(
            member_id=member_id,
            start_date__lt=end_date,
            end_date__gt=start_date,
        )
        .annotate(
            current_status=Subquery(latest_status),
        )
        .filter(
            Q(current_status__isnull=True) | ~Q(current_status=ContractStatus.CANCELLED)
        )
        .exists()
    )


def get_idempotency_record(
    *,
    registered_by_id: int,
    idempotency_key_hash: str,
) -> ContractIdempotency | None:
    """Retrieve an idempotency record by operator and key hash."""

    return ContractIdempotency.objects.filter(
        registered_by_id=registered_by_id,
        idempotency_key_hash=idempotency_key_hash,
    ).first()


def reserve_idempotency_key(
    *,
    registered_by,
    idempotency_key_hash: str,
    request_fingerprint: str,
) -> ContractIdempotency:
    """Insert an in-progress idempotency reservation inside a transaction."""

    return ContractIdempotency.objects.create(
        registered_by=registered_by,
        idempotency_key_hash=idempotency_key_hash,
        request_fingerprint=request_fingerprint,
    )


def complete_idempotency_reservation(
    *,
    reservation: ContractIdempotency,
    contract: Contract,
    response: dict,
) -> ContractIdempotency:
    """Store the finalized contract link and serialized response."""

    reservation.contract = contract
    reservation.response = response
    reservation.save(update_fields=["contract", "response"])
    return reservation
