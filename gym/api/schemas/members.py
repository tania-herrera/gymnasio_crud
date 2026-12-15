from datetime import date
from typing import Optional
from api.schemas.persons import PersonOut
from ninja import Schema
from pydantic import Field


class MemberCreateIn(Schema):
    """Member Create Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    dni_nie: str
    first_name: str
    last_name: str
    date_of_birth: date
    address: str = ""
    email: str
    venue_id: int
    phone: str = ""


class MemberSchema(Schema):
    """Member Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    id: Optional[int] = None
    person_id: int
    venue_id: int
    user_id: Optional[int] = None
    status: bool = True


class MemberDetailOut(Schema):
    """Member Detail Output Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    id: int
    venue_id: int
    user_id: Optional[int] = None
    status: bool
    person: PersonOut


class MemberUpdateIn(Schema):
    """Member Update Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    dni_nie: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    venue_id: Optional[int] = None


class MemberListOut(Schema):
    """Member List Output Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    id: int
    first_name: str = Field(..., alias="person.first_name")
    last_name: str = Field(..., alias="person.last_name")
    dni_nie: str = Field(..., alias="person.dni_nie")
    venue_id: int
    venue_name: str = Field(..., alias="venue.name")
