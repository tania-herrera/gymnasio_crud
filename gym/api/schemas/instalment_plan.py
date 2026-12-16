"""Schemas for InstalmentPlan endpoints (US-02 / CT-02)."""

from decimal import Decimal

from ninja import Schema
from pydantic import Field, field_validator


class InstalmentPlanIn(Schema):
    """Input schema for creating an InstalmentPlan."""

    name: str = Field(..., min_length=1, max_length=100)
    duration: int = Field(..., gt=0)
    price: Decimal = Field(..., gt=Decimal("0.00"), max_digits=10, decimal_places=2)
    status: bool = True

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Plan name cannot be empty or whitespace.")
        return cleaned


class InstalmentPlanUpdate(Schema):
    """Input schema for partially updating an InstalmentPlan.

    Fields may be omitted to preserve current values, but explicit null values
    are rejected with 422 Unprocessable Entity.
    """

    name: str = Field(default=None, min_length=1, max_length=100)
    duration: int = Field(default=None, gt=0)
    price: Decimal = Field(
        default=None, gt=Decimal("0.00"), max_digits=10, decimal_places=2
    )
    status: bool = Field(default=None)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Plan name cannot be empty or whitespace.")
        return cleaned


class InstalmentPlanStatusIn(Schema):
    """Input schema for enabling or disabling an InstalmentPlan."""

    status: bool


class InstalmentPlanOut(Schema):
    """Output schema representing an InstalmentPlan."""

    id: int
    name: str
    duration: int
    price: Decimal
    status: bool


class ErrorResponse(Schema):
    """Standard error detail response schema."""

    detail: str
