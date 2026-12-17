"""Member endpoints for the Gym REST API."""

from typing import Optional

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Status
from ninja.errors import HttpError
from ninja.pagination import paginate

from api.logs import get
from api.models import Contract, ContractStatusHistory, Member, Payment, Person, Venue
from api.permissions import can_access_member_resource
from api.routers.member_contracts import register_member_contracts
from api.routers.member_payments import register_member_payments
from api.schemas.members import (
    ErrorResponse,
    MemberCreateIn,
    MemberDetailOut,
    MemberListOut,
    MemberSchema,
    MemberUpdateIn,
)
from api.validators import normalize_dni_nie

User = get_user_model()

router = Router(tags=["Members"])
logger = get()


@router.post(
    "/",
    response={201: MemberSchema, 200: MemberSchema},
    summary="Register a member",
    description=(
        "Create a Member. If the Person already exists and has a user account, "
        "only dni_nie and venue_id are required. If the Person does not exist, "
        "first_name, last_name, date_of_birth and email are also required. "
        "Repeating the same request is idempotent (returns 200 on subsequent calls)."
    ),
)
def create_member(request, payload: MemberCreateIn):
    if not Venue.objects.filter(id=payload.venue_id).exists():
        logger.warning(
            "create_member rejected: venue_id=%s not found (user=%s)",
            payload.venue_id,
            request.auth,
        )
        raise HttpError(400, "Venue does not exist")

    dni_nie = normalize_dni_nie(payload.dni_nie)
    existing_person = Person.objects.filter(dni_nie=dni_nie).first()

    if existing_person:
        if not existing_person.user_id:
            logger.warning(
                "create_member rejected: person dni=%s has no linked account (user=%s)",
                dni_nie,
                request.auth,
            )
            raise HttpError(409, "Person has no linked account")
        existing_member = Member.objects.filter(person=existing_person).first()
        if existing_member:
            logger.info(
                "create_member idempotent: member id=%s dni=%s already exists (user=%s)",
                existing_member.id,
                dni_nie,
                request.auth,
            )
            return Status(200, existing_member)
        member = Member.objects.create(
            person=existing_person, venue_id=payload.venue_id
        )
        logger.info(
            "create_member: id=%s linked existing person dni=%s venue_id=%s (user=%s)",
            member.id,
            dni_nie,
            payload.venue_id,
            request.auth,
        )
        return Status(201, member)

    # New person — all fields required
    if not all(
        [payload.first_name, payload.last_name, payload.date_of_birth, payload.email]
    ):
        logger.warning(
            "create_member rejected: new person dni=%s missing required fields (user=%s)",
            dni_nie,
            request.auth,
        )
        raise HttpError(
            422,
            "first_name, last_name, date_of_birth and email are required for new members",
        )

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=dni_nie.lower(),
                email=payload.email,
            )
            user.set_unusable_password()
            user.save(update_fields=["password"])
            person = Person.objects.create(
                user=user,
                dni_nie=dni_nie,
                first_name=payload.first_name,
                last_name=payload.last_name,
                date_of_birth=payload.date_of_birth,
                address=payload.address,
                email=payload.email,
                phone=payload.phone,
            )
            member = Member.objects.create(person=person, venue_id=payload.venue_id)
    except IntegrityError:
        logger.warning(
            "create_member conflict: person dni=%s already exists (user=%s)",
            dni_nie,
            request.auth,
        )
        raise HttpError(409, "A person with this DNI/NIE already exists")

    logger.info(
        "create_member: id=%s new person dni=%s venue_id=%s (user=%s)",
        member.id,
        dni_nie,
        payload.venue_id,
        request.auth,
    )
    return Status(201, member)


@router.get(
    "/by-dni/{dni}",
    response={200: MemberDetailOut},
    summary="Get a member by DNI/NIE",
    description="Look up a member by DNI/NIE. Input is normalized (uppercase, no spaces or hyphens).",
)
def get_member_by_dni(request, dni: str):
    normalized = normalize_dni_nie(dni)
    try:
        member = Member.objects.select_related("person").get(person__dni_nie=normalized)
    except Member.DoesNotExist:
        logger.debug(
            "get_member_by_dni: dni=%s not found (user=%s)", normalized, request.auth
        )
        raise HttpError(404, "Member not found")
    logger.debug(
        "get_member_by_dni: id=%s dni=%s (user=%s)", member.id, normalized, request.auth
    )
    return member


@router.get(
    "/{member_id}",
    response={200: MemberDetailOut},
    summary="Get a member",
    description="Get a member with its personal data.",
)
def get_member(request, member_id: int):
    try:
        member = Member.objects.select_related("person").get(id=member_id)
    except Member.DoesNotExist:
        logger.debug("get_member: id=%s not found (user=%s)", member_id, request.auth)
        raise HttpError(404, "Member not found")
    logger.debug("get_member: id=%s (user=%s)", member_id, request.auth)
    return member


@router.patch(
    "/{member_id}",
    response={200: MemberDetailOut},
    summary="Update a member",
    description="Update the personal data or the venue of a member.",
)
def update_member(request, member_id: int, payload: MemberUpdateIn):
    try:
        member = Member.objects.select_related("person").get(id=member_id)
    except Member.DoesNotExist:
        logger.warning(
            "update_member: id=%s not found (user=%s)", member_id, request.auth
        )
        raise HttpError(404, "Member not found")

    data = payload.dict(exclude_unset=True)

    if "venue_id" in data:
        if not Venue.objects.filter(id=data["venue_id"]).exists():
            logger.warning(
                "update_member id=%s rejected: venue_id=%s not found (user=%s)",
                member_id,
                data["venue_id"],
                request.auth,
            )
            raise HttpError(400, "Venue does not exist")
        member.venue_id = data.pop("venue_id")

    if "dni_nie" in data:
        data["dni_nie"] = normalize_dni_nie(data["dni_nie"])
        if (
            Person.objects.filter(dni_nie=data["dni_nie"])
            .exclude(id=member.person_id)
            .exists()
        ):
            logger.warning(
                "update_member id=%s rejected: dni=%s already in use (user=%s)",
                member_id,
                data["dni_nie"],
                request.auth,
            )
            raise HttpError(409, "A person with this DNI/NIE already exists")

    for field, value in data.items():
        setattr(member.person, field, value)

    try:
        with transaction.atomic():
            member.person.save()
            member.save()
    except IntegrityError:
        logger.warning(
            "update_member id=%s conflict on save (user=%s)", member_id, request.auth
        )
        raise HttpError(409, "A person with this DNI/NIE already exists")

    logger.info(
        "update_member: id=%s fields=%s (user=%s)", member_id, list(data), request.auth
    )
    return member


@router.get(
    "/",
    response=list[MemberListOut],
    summary="List members",
    description="List members with pagination and optional filters.",
)
@paginate
def list_members(
    request,
    dni_nie: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    venue_id: Optional[int] = None,
):
    members = Member.objects.select_related("person", "venue").order_by("id")
    if dni_nie:
        members = members.filter(person__dni_nie__icontains=normalize_dni_nie(dni_nie))
    if first_name:
        members = members.filter(person__first_name__icontains=first_name)
    if last_name:
        members = members.filter(person__last_name__icontains=last_name)
    if venue_id is not None:
        members = members.filter(venue_id=venue_id)
    logger.debug(
        "list_members: filters=dni=%s first_name=%s last_name=%s venue_id=%s (user=%s)",
        dni_nie,
        first_name,
        last_name,
        venue_id,
        request.auth,
    )
    return members


@router.patch(
    "/{member_id}/deactivate",
    response={200: MemberDetailOut, 404: ErrorResponse},
    summary="Deactivate a member (logical deletion)",
    description=(
        "Marks a member as inactive (status=False) without deleting the member, "
        "person, or any historical contracts, payments, bookings, or access logs. "
        "This operation is idempotent."
    ),
)
@transaction.atomic
def deactivate_member(request, member_id: int):
    member = get_object_or_404(Member.objects.select_related("person"), id=member_id)
    if member.status:
        member.status = False
        member.save(update_fields=["status"])
        logger.info(
            "deactivate_member: id=%s dni=%s deactivated (user=%s)",
            member_id,
            member.person.dni_nie,
            request.auth,
        )
    else:
        logger.debug(
            "deactivate_member: id=%s already inactive (user=%s)",
            member_id,
            request.auth,
        )
    return Status(200, member)


def _can_view_member_contracts(user, member_id: int) -> bool:
    """Allow authorized operators or the member owner holding api.view_contract (US-09)."""
    return can_access_member_resource(user, member_id, "api.view_contract")


def _can_view_member_payments(user, member_id: int) -> bool:
    """Allow authorized operators or the member owner holding api.view_payment (US-10)."""
    return can_access_member_resource(user, member_id, "api.view_payment")


def _can_export_member_payments(user, member_id: int) -> bool:
    """Separate export policy allowing operators or member owners holding api.view_payment (US-10 CSV)."""
    return can_access_member_resource(user, member_id, "api.view_payment")


register_member_contracts(
    router,
    Member,
    Contract,
    ContractStatusHistory,
    can_view=_can_view_member_contracts,
)
register_member_payments(
    router,
    Member,
    Payment,
    _can_view_member_payments,
    can_export=_can_export_member_payments,
)
