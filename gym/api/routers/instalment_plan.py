"""CRUD endpoints for InstalmentPlan (US-02 / CT-02)."""

import hashlib
import json

from django.core.cache import cache
from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from ninja import Header, Router
from ninja.errors import HttpError

from api.models.instalment_plan import ContractCheckUnavailableError, InstalmentPlan
from api.schemas.instalment_plan import (
    ErrorResponse,
    InstalmentPlanIn,
    InstalmentPlanOut,
    InstalmentPlanStatusIn,
    InstalmentPlanUpdate,
)

router = Router(tags=["Instalment Plans"])

IDEMPOTENCY_TTL_SECONDS = 60 * 60 * 24  # 24 hours
COMMERCIAL_FIELDS = {"name", "duration", "price"}


def _is_duplicate_name_integrity_error(exc: IntegrityError) -> bool:
    """Return True only when IntegrityError is caused by duplicate plan name."""
    message = str(exc).lower()
    return (
        "instalment_plan_name" in message
        or ("unique" in message and "name" in message)
        or "duplicate key value violates unique constraint" in message
        and "name" in message
    )


def _compute_payload_fingerprint(payload: InstalmentPlanIn) -> str:
    """Build a deterministic SHA-256 hash of the normalized creation payload."""
    canonical = json.dumps(
        {
            "name": payload.name.strip(),
            "duration": payload.duration,
            "price": str(payload.price),
            "status": payload.status,
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@router.post(
    "/",
    response={201: InstalmentPlanOut, 409: ErrorResponse, 422: ErrorResponse},
    summary="Create an instalment plan",
    description=(
        "Creates a new instalment plan with a unique commercial name. "
        "Supports Idempotency-Key header to safely retry requests."
    ),
)
def create_instalment_plan(
    request,
    payload: InstalmentPlanIn,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    cache_key = None
    fingerprint = None

    if idempotency_key is not None:
        cleaned_key = idempotency_key.strip()
        if not cleaned_key:
            raise HttpError(422, "Idempotency-Key header cannot be blank.")
        cache_key = f"idempotency:instalment_plan:{cleaned_key}"
        fingerprint = _compute_payload_fingerprint(payload)
        cached_entry = cache.get(cache_key)

        if cached_entry is not None:
            if cached_entry["fingerprint"] != fingerprint:
                raise HttpError(
                    409,
                    "Idempotency-Key has already been used with a different payload.",
                )
            existing_plan = InstalmentPlan.objects.filter(
                id=cached_entry["plan_id"]
            ).first()
            if existing_plan is not None:
                return 201, existing_plan
            return 201, InstalmentPlanOut(**cached_entry["response"])

    if InstalmentPlan.objects.filter(name__iexact=payload.name).exists():
        raise HttpError(
            409, f"An instalment plan named '{payload.name}' already exists."
        )

    try:
        plan = InstalmentPlan.objects.create(
            name=payload.name,
            duration=payload.duration,
            price=payload.price,
            status=payload.status,
        )
    except IntegrityError as exc:
        if _is_duplicate_name_integrity_error(exc):
            raise HttpError(
                409, f"An instalment plan named '{payload.name}' already exists."
            ) from exc
        raise

    if cache_key is not None and fingerprint is not None:
        serialized = InstalmentPlanOut.from_orm(plan).model_dump(mode="json")
        cache.set(
            cache_key,
            {
                "fingerprint": fingerprint,
                "plan_id": plan.id,
                "response": serialized,
            },
            timeout=IDEMPOTENCY_TTL_SECONDS,
        )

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
        503: ErrorResponse,
    },
    summary="Update an instalment plan",
    description=(
        "Partially updates an instalment plan. Commercial terms (name, duration, "
        "price) cannot be modified if the plan has associated contracts."
    ),
)
def update_instalment_plan(request, plan_id: int, payload: InstalmentPlanUpdate):
    plan = get_object_or_404(InstalmentPlan, id=plan_id)
    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        return 200, plan

    if any(field in changes for field in COMMERCIAL_FIELDS):
        try:
            in_use = plan.has_contracts()
        except ContractCheckUnavailableError as exc:
            raise HttpError(503, str(exc)) from exc

        if in_use:
            raise HttpError(
                409,
                "Cannot modify commercial terms (name, duration, price) "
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
        if _is_duplicate_name_integrity_error(exc):
            raise HttpError(
                409, "An instalment plan with that name already exists."
            ) from exc
        raise

    return 200, plan


@router.patch(
    "/{plan_id}/status",
    response={200: InstalmentPlanOut, 404: ErrorResponse, 422: ErrorResponse},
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
