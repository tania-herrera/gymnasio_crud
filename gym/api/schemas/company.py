"""Schemas for the Gym REST API."""

from typing import Any

from pydantic import field_validator

from ninja import ModelSchema

from api.models import Company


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
