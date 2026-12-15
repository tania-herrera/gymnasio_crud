"""CRUD endpoints for InstalmentPlan (US-02 / CT-02)."""

from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from api.models import InstalmentPlan
from api.schemas.instalment_plan import (
    ErrorResponse,
    InstalmentPlanIn,
    InstalmentPlanOut,
    InstalmentPlanStatusIn,
    InstalmentPlanUpdate,
)

router = Router(tags=["Instalment Plans"])


@router.post(
    "/",
    response={201: InstalmentPlanOut, 409: ErrorResponse, 422: ErrorResponse},
    summary="Create an instalment plan",
    description="Creates a new active instalment plan with a unique commercial name.",
)
def create_instalment_plan(request, payload: InstalmentPlanIn):
    if InstalmentPlan.objects.filter(name__iexact=payload.name).exists():
        raise HttpError(
            409, f"An instalment plan named '{payload.name}' already exists."
        )

    try:
        plan = InstalmentPlan.objects.create(
            name=payload.name,
            duration=payload.duration,
            price=payload.price,
            payment_frequency=payload.payment_frequency,
            status=True,
        )
    except IntegrityError as exc:
        raise HttpError(
            409, f"An instalment plan named '{payload.name}' already exists."
        ) from exc

    return 201, plan


@router.get(
    "/",
    response={200: list[InstalmentPlanOut]},
    summary="List instalment plans",
    description="Returns all instalment plans, optionally filtered by active status.",
)
def list_instalment_plans(request, status: bool | None = None):
    queryset = InstalmentPlan.objects.all()
    if status is not None:
        queryset = queryset.filter(status=status)
    return list(queryset)


@router.get(
    "/{plan_id}",
    response={200: InstalmentPlanOut, 404: ErrorResponse},
    summary="Retrieve an instalment plan",
    description="Returns the details of a specific instalment plan by its ID.",
)
def get_instalment_plan(request, plan_id: int):
    return get_object_or_404(InstalmentPlan, id=plan_id)


@router.patch(
    "/{plan_id}",
    response={
        200: InstalmentPlanOut,
        404: ErrorResponse,
        409: ErrorResponse,
        422: ErrorResponse,
    },
    summary="Update an instalment plan",
    description=(
        "Partially updates an instalment plan. Commercial terms (duration, price, "
        "payment_frequency) cannot be modified if the plan has associated contracts."
    ),
)
def update_instalment_plan(request, plan_id: int, payload: InstalmentPlanUpdate):
    plan = get_object_or_404(InstalmentPlan, id=plan_id)
    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        return 200, plan

    commercial_fields = {"duration", "price", "payment_frequency"}
    if plan.has_contracts() and any(field in changes for field in commercial_fields):
        raise HttpError(
            409,
            "Cannot modify commercial terms (duration, price, payment_frequency) "
            "of a plan with existing contracts.",
        )

    if "name" in changes:
        duplicate = (
            InstalmentPlan.objects.filter(name__iexact=changes["name"])
            .exclude(id=plan.id)
            .exists()
        )
        if duplicate:
            raise HttpError(
                409, f"An instalment plan named '{changes['name']}' already exists."
            )

    for field, value in changes.items():
        setattr(plan, field, value)

    try:
        plan.save()
    except IntegrityError as exc:
        raise HttpError(
            409, "An instalment plan with that name already exists."
        ) from exc

    return 200, plan


@router.patch(
    "/{plan_id}/status",
    response={200: InstalmentPlanOut, 404: ErrorResponse},
    summary="Enable or disable an instalment plan",
    description="Idempotently updates the active status of an instalment plan.",
)
def update_instalment_plan_status(
    request, plan_id: int, payload: InstalmentPlanStatusIn
):
    plan = get_object_or_404(InstalmentPlan, id=plan_id)
    if plan.status != payload.status:
        plan.status = payload.status
        plan.save(update_fields=["status"])
    return 200, plan


@router.delete(
    "/{plan_id}",
    response={204: None, 404: ErrorResponse, 409: ErrorResponse},
    summary="Delete an instalment plan",
    description="Physically deletes an instalment plan only if it has no associated contracts.",
)
def delete_instalment_plan(request, plan_id: int):
    plan = get_object_or_404(InstalmentPlan, id=plan_id)
    if plan.has_contracts():
        raise HttpError(
            409,
            "Cannot delete an instalment plan that has associated contracts; "
            "disable it instead.",
        )
    plan.delete()
    return 204, None
