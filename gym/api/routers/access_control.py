"""Endpoints for Manual Member Access Control (US-14 / CT-06)."""

import hashlib
import json
from datetime import datetime

from django.apps import apps
from django.db import IntegrityError, transaction
from django.utils import timezone
from ninja import Header, Router, Status
from ninja.errors import HttpError

from api.models.contract_status import ContractStatus
from api.models import AccessControl, Member, Person, Venue
from api.schemas.access_control import (
    AccessControlIn,
    AccessControlOut,
    ErrorResponse,
)
from api.validators import normalize_dni_nie

router = Router(tags=["Access Control"])


def _authorize_reception_operator(user) -> None:
    """Verify the authenticated Django user is authorized to log entries (CT-06 §7.4)."""
    if user is None or not getattr(user, "is_authenticated", False):
        raise HttpError(401, "Authentication credentials were not provided.")

    try:
        employee_model = apps.get_model("api", "Employee")
    except LookupError:
        employee_model = None

    if employee_model is not None:
        employee = (
            employee_model.objects.select_related("person")
            .filter(person__user_id=user.id)
            .first()
        )
        if (
            employee is not None
            and getattr(employee, "status", False)
            and getattr(employee.person, "status", False)
            and user.has_perm("api.add_accesscontrol")
        ):
            return
        raise HttpError(
            403,
            "An active employee profile with access-control permissions is required.",
        )

    if getattr(user, "is_active", False) and user.has_perm("api.add_accesscontrol"):
        return

    raise HttpError(
        403,
        "You do not have employee permissions to register member entries.",
    )


def _has_valid_active_contract(member: Member, access_date: datetime) -> bool:
    """Check whether the member holds an active contract covering access_date (CT-06 §7.5)."""
    try:
        contract_model = apps.get_model("api", "Contract")
    except LookupError:
        return False

    contracts = contract_model.objects.filter(
        member_id=member.id,
        start_date__lte=access_date,
        end_date__gt=access_date,
    )

    try:
        history_model = apps.get_model("api", "ContractStatusHistory")
    except LookupError:
        history_model = None

    if history_model is not None:
        for contract in contracts:
            latest_status = (
                history_model.objects.filter(contract_id=contract.id)
                .order_by("-changed_at", "-id")
                .values_list("status", flat=True)
                .first()
            )
            if latest_status == ContractStatus.ACTIVE:
                return True
        return False

    return contracts.filter(status=ContractStatus.ACTIVE).exists()


def _evaluate_access_eligibility(
    member: Member, venue: Venue, access_date: datetime
) -> tuple[bool, str | None]:
    """Evaluate all CT-06 §7.5 eligibility rules for an identified member."""
    if not venue.status:
        return False, "Target venue is currently inactive."
    if not member.person.status:
        return False, "Person record associated with member is inactive."
    if not member.status:
        return False, "Member profile is inactive."
    if not _has_valid_active_contract(member, access_date):
        return False, "Member does not have an active contract valid for this date."
    return True, None


def _serialize_access_control(
    entry: AccessControl, detail: str | None = None
) -> AccessControlOut:
    """Map an AccessControl instance into AccessControlOut."""
    return AccessControlOut(
        id=entry.id,
        member_id=entry.member_id,
        registered_by_id=entry.registered_by_id,
        venue_id=entry.venue_id,
        access_method=entry.access_method,
        access_date=entry.access_date,
        result=entry.result,
        dni_nie=entry.member.person.dni_nie,
        first_name=entry.member.person.first_name,
        last_name=entry.member.person.last_name,
        detail=detail,
    )


def _compute_payload_fingerprint(payload: AccessControlIn) -> str:
    """Compute a deterministic SHA-256 fingerprint for idempotency checks."""
    canonical = json.dumps(
        {
            "dni_nie": normalize_dni_nie(payload.dni_nie),
            "venue_id": payload.venue_id,
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _replay_entry(entry: AccessControl, fingerprint: str):
    """Replay the original result, or reject reuse with a different payload."""
    if entry.request_fingerprint != fingerprint:
        raise HttpError(
            409, "Idempotency-Key has already been used with a different payload."
        )
    status_code = 201 if entry.result == AccessControl.AccessResult.ALLOWED else 403
    return Status(
        status_code,
        _serialize_access_control(entry, detail=entry.denial_detail),
    )


@router.post(
    "/",
    response={
        201: AccessControlOut,
        403: AccessControlOut,
        404: ErrorResponse,
        409: ErrorResponse,
        422: ErrorResponse,
    },
    summary="Register a manual member entry",
    description=(
        "Identifies a member by DNI/NIE (PERSON -> MEMBER), checks eligibility "
        "(CT-06 / US-12), and persists the attempt in ACCESS_CONTROL as allowed "
        "(201) or denied (403). Supports Idempotency-Key header."
    ),
)
def register_member_entry(
    request,
    payload: AccessControlIn,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    _authorize_reception_operator(request.auth)

    cleaned_key = None
    fingerprint = None
    if idempotency_key is not None:
        cleaned_key = idempotency_key.strip()
        if not cleaned_key:
            raise HttpError(422, "Idempotency-Key header cannot be blank.")
        if len(cleaned_key) > 255:
            raise HttpError(422, "Idempotency-Key header is too long.")
        fingerprint = _compute_payload_fingerprint(payload)
        previous = (
            AccessControl.objects.select_related("member__person")
            .filter(registered_by=request.auth, idempotency_key=cleaned_key)
            .first()
        )
        if previous is not None:
            return _replay_entry(previous, fingerprint)

    normalized_dni = normalize_dni_nie(payload.dni_nie)
    person = Person.objects.filter(dni_nie=normalized_dni).first()
    if person is None:
        raise HttpError(404, "No person found with the provided DNI/NIE.")

    member = Member.objects.select_related("person").filter(person=person).first()
    if member is None:
        raise HttpError(404, "No member profile found for the provided DNI/NIE.")

    venue = Venue.objects.filter(id=payload.venue_id).first()
    if venue is None:
        raise HttpError(404, "Venue not found.")

    access_date = timezone.now()
    allowed, reason = _evaluate_access_eligibility(member, venue, access_date)
    result = (
        AccessControl.AccessResult.ALLOWED
        if allowed
        else AccessControl.AccessResult.DENIED
    )

    try:
        with transaction.atomic():
            entry = AccessControl.objects.create(
                member=member,
                registered_by=request.auth,
                venue=venue,
                access_method=AccessControl.AccessMethod.MANUAL,
                access_date=access_date,
                result=result,
                idempotency_key=cleaned_key,
                request_fingerprint=fingerprint,
                denial_detail=reason,
            )
    except IntegrityError:
        # A concurrent request may have committed the same key first.
        if cleaned_key is None:
            raise
        previous = (
            AccessControl.objects.select_related("member__person")
            .filter(registered_by=request.auth, idempotency_key=cleaned_key)
            .first()
        )
        if previous is None:
            raise
        return _replay_entry(previous, fingerprint)

    status_code = 201 if allowed else 403
    out_schema = _serialize_access_control(entry, detail=reason)

    return Status(status_code, out_schema)
