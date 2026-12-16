"""Member endpoints for the Gym REST API."""

from typing import Optional

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Status
from ninja.errors import HttpError
from ninja.pagination import paginate

from api.models import Member, Person, Venue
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

router = Router()


@router.post(
    "/",
    response={201: MemberSchema},
    summary="Register a member",
    description="Create a Person and its Member profile.",
)
def create_member(request, payload: MemberCreateIn):
    if not Venue.objects.filter(id=payload.venue_id).exists():
        raise HttpError(400, "Venue does not exist")

    dni_nie = normalize_dni_nie(payload.dni_nie)
    if Person.objects.filter(dni_nie=dni_nie).exists():
        raise HttpError(409, "A person with this DNI/NIE already exists")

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
        raise HttpError(409, "A person with this DNI/NIE already exists")

    return Status(201, member)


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
        raise HttpError(404, "Member not found")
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
        raise HttpError(404, "Member not found")

    data = payload.dict(exclude_unset=True)

    if "venue_id" in data:
        if not Venue.objects.filter(id=data["venue_id"]).exists():
            raise HttpError(400, "Venue does not exist")
        member.venue_id = data.pop("venue_id")

    if "dni_nie" in data:
        data["dni_nie"] = normalize_dni_nie(data["dni_nie"])
        if (
            Person.objects.filter(dni_nie=data["dni_nie"])
            .exclude(id=member.person_id)
            .exists()
        ):
            raise HttpError(409, "A person with this DNI/NIE already exists")

    for field, value in data.items():
        setattr(member.person, field, value)

    try:
        with transaction.atomic():
            member.person.save()
            member.save()
    except IntegrityError:
        raise HttpError(409, "A person with this DNI/NIE already exists")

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

    return Status(200, member)
