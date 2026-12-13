"""Endpoints for Member Entry & Access Control (US-14)."""

from django.shortcuts import get_object_or_404
from ninja import Router

from .models import Member, MemberEntry, Venue
from .schemas import ErrorResponse, MemberEntryIn, MemberEntryOut

router = Router()


def _validate_access_conditions(member: Member, venue: Venue) -> tuple[bool, str]:
    """Validate whether a member meets access requirements (US-12 contract hook)."""
    if not venue.status:
        return False, "Target venue is currently inactive."
    if not member.status or not member.person.status:
        return False, "Member account is inactive or deactivated."
    return True, ""


def _serialize_entry(entry: MemberEntry) -> dict:
    """Serialize a MemberEntry instance into MemberEntryOut format."""
    return {
        "id": entry.id,
        "member_id": entry.member_id,
        "dni_nie": entry.member.person.dni_nie,
        "first_name": entry.member.person.first_name,
        "last_name": entry.member.person.last_name,
        "venue_id": entry.venue_id,
        "entry_datetime": entry.entry_datetime.isoformat(),
    }


@router.post(
    "/",
    response={201: MemberEntryOut, 403: ErrorResponse, 404: ErrorResponse},
    summary="Register a member entry",
    description=(
        "Finds a member by NIF/NIE, checks their access conditions (US-12), "
        "and records a new entry in the specified venue."
    ),
)
def register_member_entry(request, payload: MemberEntryIn):
    normalized_dni = payload.dni_nie.strip().upper()
    member = get_object_or_404(
        Member.objects.select_related("person"),
        person__dni_nie__iexact=normalized_dni,
    )
    venue = get_object_or_404(Venue, id=payload.venue_id)

    allowed, reason = _validate_access_conditions(member, venue)
    if not allowed:
        return 403, {"detail": reason}

    entry = MemberEntry.objects.create(member=member, venue=venue)
    return 201, _serialize_entry(entry)
