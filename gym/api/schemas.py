"""Schemas for the Gym REST API."""

from typing import Optional
from datetime import date

from ninja import Schema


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


class PersonOut(Schema):
    """Person Output Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    id: int
    dni_nie: str
    first_name: str
    last_name: str
    date_of_birth: Optional[date] = None
    address: str
    email: str
    phone: str
    status: bool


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
