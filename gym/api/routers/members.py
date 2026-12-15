"""Member endpoints for the Gym REST API."""

from django.db import IntegrityError, transaction
from ninja import Router, Status
from ninja.errors import HttpError
from api.schemas.members import (
    MemberCreateIn,
    MemberDetailOut,
    MemberSchema,
    MemberUpdateIn,
)

from api.models import Member, Person, Venue

router = Router()


def normalize_dni_nie(value: str) -> str:
    """Remove spaces and hyphens and use uppercase."""
    return value.replace(" ", "").replace("-", "").upper()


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
            person = Person.objects.create(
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
