"""Schemas for AccessControl endpoints (US-14 / CT-06)."""

from datetime import datetime
from typing import Literal

from ninja import Schema
from pydantic import Field, field_validator


class AccessControlIn(Schema):
    """Input schema to register a manual access attempt at reception."""

    dni_nie: str = Field(..., min_length=1, max_length=20)
    venue_id: int = Field(..., gt=0)

    @field_validator("dni_nie")
    @classmethod
    def dni_nie_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("DNI/NIE cannot be empty or whitespace.")
        return cleaned


class AccessControlOut(Schema):
    """Output schema representing a persisted ACCESS_CONTROL attempt."""

    id: int
    member_id: int
    registered_by_id: int
    venue_id: int
    access_method: Literal["manual"]
    access_date: datetime
    result: Literal["allowed", "denied"]
    dni_nie: str
    first_name: str
    last_name: str
    detail: str | None = None


class ErrorResponse(Schema):
    """Standard error detail response schema."""

    detail: str
