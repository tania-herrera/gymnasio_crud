"""Schemas for the Gym REST API."""

from typing import Optional

from ninja import Schema

from api.schemas.persons import PersonRegistrationIn


class LoginIn(Schema):
    """Login Schema."""

    username: str
    password: str


class RegisterIn(Schema):
    """Register Schema.

    The optional person object creates or links the personal record associated
    with the new Django account. Credentials remain in this authentication flow,
    not in the member registration payload.
    """

    username: str
    email: str
    password: str
    person: Optional[PersonRegistrationIn] = None


class TokenOut(Schema):
    """Token Schema."""

    access_token: str
    token_type: str = "bearer"
