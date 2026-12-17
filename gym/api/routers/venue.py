"""Venue Router for the gym API."""

from django.shortcuts import get_object_or_404
from ninja import Router, Status

from api.logs import get
from api.models import Venue
from api.schemas.venue import VenueIn, VenueOut

router = Router(tags=["Venues"])
logger = get()


@router.post("/", response={201: VenueOut})
def create_venue(request, payload: VenueIn):
    """Create a new venue.

    Args:
        request (obj): Request object.
        payload (VenueIn): Venue input schema containing the details of the venue to be created.

    Returns:
        VenueOut: Created venue object with status 201.
    """
    venue = Venue.objects.create(**payload.model_dump(by_alias=True))
    logger.info(
        "create_venue: id=%s name=%s company_id=%s (user=%s)",
        venue.id,
        venue.name,
        venue.company_id,  # Django auto-generates company_id column from company field
        request.auth,
    )
    return Status(201, venue)


@router.get("/", response=list[VenueOut])
def list_venues(request):
    """List all venues.

    Args:
        request (obj): Request object.

    Returns:
        list[VenueOut]: A list of all venues.
    """
    venues = Venue.objects.order_by("id")
    logger.debug(
        "list_venues: returned %s records (user=%s)", venues.count(), request.auth
    )
    return venues


@router.get("/{venue_id}", response=VenueOut)
def get_venue(request, venue_id: int):
    """Get a specific venue.

    Args:
        request (obj): Request object.
        venue_id (int): The ID of the venue to retrieve.

    Returns:
        VenueOut: The details of the requested venue.
    """
    venue = get_object_or_404(Venue, id=venue_id)
    logger.debug("get_venue: id=%s (user=%s)", venue_id, request.auth)
    return venue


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
    logger.info(
        "update_venue: id=%s name=%s (user=%s)",
        venue.id,
        venue.name,
        request.auth,
    )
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
    logger.info("delete_venue: id=%s deactivated (user=%s)", venue_id, request.auth)
    return Status(204, None)
