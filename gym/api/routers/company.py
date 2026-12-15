"""Company Router for the gym API."""

from django.shortcuts import get_object_or_404
from ninja import Router, Status
from ninja.errors import HttpError

from api.models import Company
from api.schemas.company import CompanyIn, CompanyOut

router = Router(tags=["Company"])


@router.post("/", response={201: CompanyOut})
def create_company(request, payload: CompanyIn):
    """Create a new company.

    Args:
        request (obj): Request object.
        payload (CompanyIn): Company input schema containing the details of the company to be created.

    Returns:
        CompanyOut: Created company object with status 201.

    Raises:
        HttpError: 400 if a company already exists.
    """
    if Company.objects.exists():
        raise HttpError(400, "Only one company can be created.")
    return Status(201, Company.objects.create(**payload.dict()))


@router.get("/", response=list[CompanyOut])
def list_companies(request):
    """List all companies.

    Args:
        request (obj): Request object.

    Returns:
        list[CompanyOut]: A list of all companies.
    """
    return Company.objects.order_by("id")


@router.get("/{company_id}", response=CompanyOut)
def get_company(request, company_id: int):
    """Get a specific company.

    Args:
        request (obj): Request object.
        company_id (int): The ID of the company to retrieve.

    Returns:
        CompanyOut: The details of the requested company.
    """
    return get_object_or_404(Company, id=company_id)


@router.put("/{company_id}", response=CompanyOut)
def update_company(request, company_id: int, payload: CompanyIn):
    """Update a specific company.

    Args:
        request (obj): Request object.
        company_id (int): The ID of the company to update.
        payload (CompanyIn): Company input schema containing the updated details.

    Returns:
        CompanyOut: The updated company details.
    """
    company = get_object_or_404(Company, id=company_id)
    for attr, value in payload.dict().items():
        setattr(company, attr, value)
    company.save()
    return company


@router.delete("/{company_id}", response={204: None})
def delete_company(request, company_id: int):
    """Disable a specific company by setting its status to False.

    Args:
        request (obj): Request object.
        company_id (int): The ID of the company to disable.

    Returns:
        Status: The status of the operation.
    """
    company = get_object_or_404(Company, id=company_id)
    company.status = False
    company.save()
    return Status(204, None)
