"""Schemas for the Gym REST API."""

from typing import Optional

from ninja import Schema

from api.schemas.persons import PersonRegistrationIn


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
    person: Optional[PersonRegistrationIn] = None


class TokenOut(Schema):
    """Token Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    access_token: str
    token_type: str = "bearer"
