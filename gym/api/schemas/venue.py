"""Schemas for the Gym REST API."""

from typing import Any

from pydantic import field_validator

from ninja import ModelSchema

from api.models import Venue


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
