from datetime import date
from typing import Optional

from api.schemas.persons import PersonOut
from ninja import Schema
from pydantic import Field


class MemberCreateIn(Schema):
    """Register a member profile for an existing Person with a linked account."""

    dni_nie: str
    venue_id: int


class MemberSchema(Schema):
    """Member Schema."""

    id: Optional[int] = None
    person_id: int
    venue_id: int
    status: bool = True


class MemberDetailOut(Schema):
    """Member Detail Output Schema."""

    id: int
    venue_id: int
    status: bool
    person: PersonOut


class MemberUpdateIn(Schema):
    """Member Update Schema."""

    dni_nie: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    venue_id: Optional[int] = None


class MemberListOut(Schema):
    """Member List Output Schema."""

    id: int
    first_name: str = Field(..., alias="person.first_name")
    last_name: str = Field(..., alias="person.last_name")
    dni_nie: str = Field(..., alias="person.dni_nie")
    venue_id: int
    venue_name: str = Field(..., alias="venue.name")
