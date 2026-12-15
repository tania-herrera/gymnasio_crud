"""Venue Router for the gym API."""

from django.shortcuts import get_object_or_404
from ninja import Router, Status

from api.models import Venue
from api.schemas.venue import VenueIn, VenueOut

router = Router(tags=["Venues"])


@router.post("/", response={201: VenueOut})
def create_venue(request, payload: VenueIn):
    """Create a new venue.

    Args:
        request (obj): Request object.
        payload (VenueIn): Venue input schema containing the details of the venue to be created.

    Returns:
        VenueOut: Created venue object with status 201.
    """
    return Status(201, Venue.objects.create(**payload.model_dump(by_alias=True)))


@router.get("/", response=list[VenueOut])
def list_venues(request):
    """List all venues.

    Args:
        request (obj): Request object.

    Returns:
        list[VenueOut]: A list of all venues.
    """
    return Venue.objects.order_by("id")


@router.get("/{venue_id}", response=VenueOut)
def get_venue(request, venue_id: int):
    """Get a specific venue.

    Args:
        request (obj): Request object.
        venue_id (int): The ID of the venue to retrieve.

    Returns:
        VenueOut: The details of the requested venue.
    """
    return get_object_or_404(Venue, id=venue_id)


@router.put("/{venue_id}", response=VenueOut)
def update_venue(request, venue_id: int, payload: VenueIn):
    """Update a specific venue.

    Args:
        request (obj): Request object.
        venue_id (int): The ID of the venue to update.
        payload (VenueIn): Venue input schema containing the updated details.

    Returns:
        VenueOut: The updated venue details.
    """
    venue = get_object_or_404(Venue, id=venue_id)
    for attr, value in payload.model_dump(by_alias=True).items():
        setattr(venue, attr, value)
    venue.save()
    return venue


@router.delete("/{venue_id}", response={204: None})
def delete_venue(request, venue_id: int):
    """Disable a specific venue by setting its status to False.

    Args:
        request (obj): Request object.
        venue_id (int): The ID of the venue to disable.

    Returns:
        Status: The status of the operation.
    """
    venue = get_object_or_404(Venue, id=venue_id)
    venue.status = False
    venue.save()
    return Status(204, None)
