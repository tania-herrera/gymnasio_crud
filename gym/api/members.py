"""Endpoints for Member management (US-22: Deactivation & US-14: Lookup by DNI)."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router

from .models import Member
from .schemas import ErrorResponse, MemberOut

router = Router()


def _serialize_member(member: Member) -> dict:
    """Map a Member instance and its linked Person into MemberOut fields."""
    return {
        "id": member.id,
        "person_id": member.person_id,
        "dni_nie": member.person.dni_nie,
        "first_name": member.person.first_name,
        "last_name": member.person.last_name,
        "venue_id": member.venue_id,
        "status": member.status,
    }


@router.get(
    "/by-dni/{dni_nie}",
    response={200: MemberOut, 404: ErrorResponse},
    summary="Find a member by NIF/NIE",
    description="Searches for a gym member using their NIF/NIE identification number.",
)
def get_member_by_dni(request, dni_nie: str):
    normalized_dni = dni_nie.strip().upper()
    member = get_object_or_404(
        Member.objects.select_related("person"),
        person__dni_nie__iexact=normalized_dni,
    )
    return 200, _serialize_member(member)


@router.get(
    "/{member_id}",
    response={200: MemberOut, 404: ErrorResponse},
    summary="Retrieve a member",
    description="Returns the profile and active/inactive status of a member by ID.",
)
def get_member(request, member_id: int):
    member = get_object_or_404(Member.objects.select_related("person"), id=member_id)
    return 200, _serialize_member(member)


@router.patch(
    "/{member_id}/deactivate",
    response={200: MemberOut, 404: ErrorResponse},
    summary="Deactivate a member (logical deletion)",
    description=(
        "Marks a member as inactive (status=False) without deleting the member, "
        "person, or any historical contracts, payments, bookings, or access logs. "
        "This operation is idempotent."
    ),
)
@transaction.atomic
def deactivate_member(request, member_id: int):
    member = get_object_or_404(
        Member.objects.select_related("person", "user"), id=member_id
    )
    if member.status:
        member.status = False
        member.save(update_fields=["status"])

    if member.user is not None and member.user.is_active:
        member.user.is_active = False
        member.user.save(update_fields=["is_active"])

    return 200, _serialize_member(member)
