"""Schemas for the Gym REST API."""

from decimal import Decimal
from typing import Literal

from ninja import Schema
from pydantic import Field, field_validator


class LoginIn(Schema):
    """Login Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    username: str
    password: str


class RegisterIn(Schema):
    """Register Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    username: str
    email: str
    password: str


class TokenOut(Schema):
    """Token Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    access_token: str
    token_type: str = "bearer"


class HelloResponse(Schema):
    """Hello Response Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    message: str


FrecuenciaPagoLiteral = Literal["pago_mensual", "pago_unico"]


class PlanCuotaIn(Schema):
    """Esquema de entrada para crear un PlanCuota (CT-02)."""

    nombre: str = Field(..., min_length=1, max_length=100)
    duracion_meses: int = Field(..., gt=0)
    precio: Decimal = Field(..., gt=Decimal("0.00"), max_digits=10, decimal_places=2)
    frecuencia_pago: FrecuenciaPagoLiteral

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del plan no puede estar vacío.")
        return cleaned


class PlanCuotaUpdate(Schema):
    """Esquema de entrada para modificar parcialmente un PlanCuota."""

    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    duracion_meses: int | None = Field(default=None, gt=0)
    precio: Decimal | None = Field(
        default=None, gt=Decimal("0.00"), max_digits=10, decimal_places=2
    )
    frecuencia_pago: FrecuenciaPagoLiteral | None = None
    activo: bool | None = None

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del plan no puede estar vacío.")
        return cleaned


class PlanCuotaEstadoIn(Schema):
    """Esquema para activar o desactivar un PlanCuota."""

    activo: bool


class PlanCuotaOut(Schema):
    """Esquema de salida con los datos completos de un PlanCuota."""

    plan_cuota_id: int
    nombre: str
    duracion_meses: int
    precio: Decimal
    frecuencia_pago: str
    activo: bool


class ErrorResponse(Schema):
    """Esquema estándar para respuestas de error."""

    detail: str
