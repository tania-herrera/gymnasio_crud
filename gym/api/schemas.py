"""Schemas for the Gym REST API."""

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


class MemberOut(Schema):
    """Output schema representing a gym member and personal identification."""

    id: int
    person_id: int
    dni_nie: str
    first_name: str
    last_name: str
    venue_id: int
    status: bool


class ErrorResponse(Schema):
    """Standard error detail response schema."""

    detail: str


class MemberEntryIn(Schema):
    """Input schema to register a member entry by NIF/NIE and venue."""

    dni_nie: str
    venue_id: int


class MemberEntryOut(Schema):
    """Output schema representing a recorded gym member entry."""

    id: int
    member_id: int
    dni_nie: str
    first_name: str
    last_name: str
    venue_id: int
    entry_datetime: str
