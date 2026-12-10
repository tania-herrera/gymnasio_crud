"""Endpoints for US-02: PlanCuota CRUD management (CT-02)."""

from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from ninja import Router

from api.models import PlanCuota
from api.schemas import (
    ErrorResponse,
    PlanCuotaEstadoIn,
    PlanCuotaIn,
    PlanCuotaOut,
    PlanCuotaUpdate,
)

router = Router(tags=["Planes de Cuota"])


@router.post(
    "/",
    response={201: PlanCuotaOut, 409: ErrorResponse},
    summary="Crear un plan de cuotas",
)
def crear_plan_cuota(request, payload: PlanCuotaIn):
    if PlanCuota.objects.filter(nombre__iexact=payload.nombre).exists():
        return 409, {"detail": "Ya existe un plan de cuotas con ese nombre."}

    try:
        plan = PlanCuota.objects.create(
            nombre=payload.nombre,
            duracion_meses=payload.duracion_meses,
            precio=payload.precio,
            frecuencia_pago=payload.frecuencia_pago,
            activo=True,
        )
    except IntegrityError:
        return 409, {"detail": "Ya existe un plan de cuotas con ese nombre."}

    return 201, plan


@router.get(
    "/",
    response=list[PlanCuotaOut],
    summary="Listar planes de cuotas",
)
def listar_planes_cuota(request, activo: bool | None = None):
    queryset = PlanCuota.objects.all()
    if activo is not None:
        queryset = queryset.filter(activo=activo)
    return list(queryset)


@router.get(
    "/{plan_cuota_id}",
    response={200: PlanCuotaOut, 404: ErrorResponse},
    summary="Consultar detalle de un plan de cuotas",
)
def obtener_plan_cuota(request, plan_cuota_id: int):
    return get_object_or_404(PlanCuota, plan_cuota_id=plan_cuota_id)


@router.patch(
    "/{plan_cuota_id}",
    response={200: PlanCuotaOut, 404: ErrorResponse, 409: ErrorResponse},
    summary="Actualizar un plan de cuotas",
)
def actualizar_plan_cuota(request, plan_cuota_id: int, payload: PlanCuotaUpdate):
    plan = get_object_or_404(PlanCuota, plan_cuota_id=plan_cuota_id)
    data = payload.model_dump(exclude_unset=True)

    # Regla CT-02 (3.5.3): si tiene contrataciones, no se alteran condiciones comerciales
    campos_comerciales = {"duracion_meses", "precio", "frecuencia_pago"}
    if plan.tiene_contrataciones() and (campos_comerciales & data.keys()):
        return 409, {
            "detail": (
                "No se pueden modificar las condiciones comerciales "
                "(duración, precio o frecuencia) de un plan con contrataciones asociadas."
            )
        }

    if "nombre" in data:
        existe_duplicado = (
            PlanCuota.objects.filter(nombre__iexact=data["nombre"])
            .exclude(plan_cuota_id=plan.plan_cuota_id)
            .exists()
        )
        if existe_duplicado:
            return 409, {"detail": "Ya existe otro plan de cuotas con ese nombre."}

    for field, value in data.items():
        setattr(plan, field, value)

    try:
        plan.save()
    except IntegrityError:
        return 409, {"detail": "Ya existe otro plan de cuotas con ese nombre."}

    return 200, plan


@router.patch(
    "/{plan_cuota_id}/estado",
    response={200: PlanCuotaOut, 404: ErrorResponse},
    summary="Activar o desactivar un plan de cuotas",
)
def cambiar_estado_plan_cuota(request, plan_cuota_id: int, payload: PlanCuotaEstadoIn):
    plan = get_object_or_404(PlanCuota, plan_cuota_id=plan_cuota_id)
    plan.activo = payload.activo
    plan.save(update_fields=["activo"])
    return 200, plan


@router.delete(
    "/{plan_cuota_id}",
    response={204: None, 404: ErrorResponse, 409: ErrorResponse},
    summary="Eliminar físicamente un plan sin contrataciones",
)
def eliminar_plan_cuota(request, plan_cuota_id: int):
    plan = get_object_or_404(PlanCuota, plan_cuota_id=plan_cuota_id)

    if plan.tiene_contrataciones():
        return 409, {
            "detail": (
                "No se puede eliminar un plan con contrataciones asociadas. "
                "Desactívelo en su lugar."
            )
        }

    try:
        plan.delete()
    except ProtectedError:
        return 409, {
            "detail": (
                "No se puede eliminar un plan con contrataciones asociadas. "
                "Desactívelo en su lugar."
            )
        }

    return 204, None
