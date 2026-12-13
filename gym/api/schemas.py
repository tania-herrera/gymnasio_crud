"""Pydantic schemas for the Gym REST API."""

from decimal import Decimal
from typing import Literal

from ninja import Schema
from pydantic import Field, field_validator


class LoginIn(Schema):
    """Input schema for user login."""

    username: str
    password: str


class RegisterIn(Schema):
    """Input schema for user registration."""

    username: str
    email: str
    password: str


class TokenOut(Schema):
    """Output schema for JWT access token."""

    access_token: str
    token_type: str = "bearer"


class HelloResponse(Schema):
    """Output schema for hello endpoint."""

    message: str


PaymentFrequencyLiteral = Literal["monthly", "one_time"]


class InstalmentPlanIn(Schema):
    """Input schema for creating an InstalmentPlan."""

    name: str = Field(..., min_length=1, max_length=100)
    duration: int = Field(..., gt=0)
    price: Decimal = Field(..., gt=Decimal("0.00"), max_digits=10, decimal_places=2)
    payment_frequency: PaymentFrequencyLiteral = "monthly"

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Plan name cannot be empty or whitespace.")
        return cleaned


class InstalmentPlanUpdate(Schema):
    """Input schema for partially updating an InstalmentPlan."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    duration: int | None = Field(default=None, gt=0)
    price: Decimal | None = Field(
        default=None, gt=Decimal("0.00"), max_digits=10, decimal_places=2
    )
    payment_frequency: PaymentFrequencyLiteral | None = None
    status: bool | None = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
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
    payment_frequency: str
    status: bool


class ErrorResponse(Schema):
    """Standard error detail response schema."""

    detail: str
