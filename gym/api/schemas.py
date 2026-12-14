"""Schemas for the Gym REST API."""

from typing import Any

from pydantic import field_validator

from ninja import Schema
from ninja import ModelSchema

from api.models import Company, Venue


class CompanyOut(ModelSchema):
    """Company output schema."""

    class Meta:
        model = Company
        fields = "__all__"

    @field_validator("phone", mode="before", check_fields=False)
    @classmethod
    def phone_to_str(cls, v: Any) -> str:
        return str(v) if v else ""


class CompanyIn(ModelSchema):
    """Company input schema (excludes auto-generated fields)."""

    class Meta:
        model = Company
        fields = [
            "name",
            "tax_id",
            "address",
            "city",
            "province",
            "zip_code",
            "phone",
            "email",
            "website",
            "currency",
            "status",
        ]


class VenueOut(ModelSchema):
    """Venue output schema."""

    class Meta:
        model = Venue
        fields = "__all__"

    @field_validator("phone", mode="before", check_fields=False)
    @classmethod
    def phone_to_str(cls, v: Any) -> str:
        return str(v) if v else ""


class VenueIn(ModelSchema):
    """Venue input schema (excludes auto-generated fields)."""

    class Meta:
        model = Venue
        fields = [
            "company_id",
            "name",
            "address",
            "city",
            "province",
            "zip_code",
            "email",
            "phone",
            "status",
        ]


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
