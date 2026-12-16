"""Member endpoints for the Gym REST API."""

from typing import Optional

from django.db import IntegrityError, transaction
from ninja import Router, Status
from ninja.errors import HttpError
from ninja.pagination import paginate

from api.models import Member, Person, Venue
from api.schemas.members import (
    MemberCreateIn,
    MemberDetailOut,
    MemberListOut,
    MemberSchema,
    MemberUpdateIn,
)
from api.validators import normalize_dni_nie

router = Router()


@router.post(
    "/",
    response={200: MemberSchema, 201: MemberSchema},
    summary="Register a member",
    description=(
        "Create a Member profile for an existing Person linked to a Django account."
    ),
)
def create_member(request, payload: MemberCreateIn):
    if not Venue.objects.filter(id=payload.venue_id).exists():
        raise HttpError(400, "Venue does not exist")

    dni_nie = normalize_dni_nie(payload.dni_nie)

    try:
        with transaction.atomic():
            try:
                person = Person.objects.select_for_update().get(dni_nie=dni_nie)
            except Person.DoesNotExist:
                raise HttpError(
                    404,
                    "Person not found. Complete account and personal registration first.",
                )

            if person.user_id is None:
                raise HttpError(
                    409,
                    "Person must be linked to a Django account before member registration.",
                )

            existing = Member.objects.filter(person=person).first()
            if existing is not None:
                if existing.venue_id == payload.venue_id:
                    return Status(200, existing)
                raise HttpError(
                    409,
                    "This person already has a member profile for another venue.",
                )

            member = Member.objects.create(
                person=person,
                venue_id=payload.venue_id,
            )
    except IntegrityError:
        existing = Member.objects.filter(person__dni_nie=dni_nie).first()
        if existing is not None and existing.venue_id == payload.venue_id:
            return Status(200, existing)
        raise HttpError(409, "A member profile already exists for this person.")

    return Status(201, member)


@router.get(
    "/by-dni/{dni_nie}",
    response={200: MemberDetailOut},
    summary="Find a member by DNI/NIE",
    description="Identify a member profile by normalized DNI/NIE (PERSON -> MEMBER).",
)
def get_member_by_dni(request, dni_nie: str):
    normalized = normalize_dni_nie(dni_nie)
    try:
        member = Member.objects.select_related("person").get(person__dni_nie=normalized)
    except Member.DoesNotExist:
        raise HttpError(404, "Member not found")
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
