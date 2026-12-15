from datetime import date
from typing import Optional

from ninja import Schema


class PersonRegistrationIn(Schema):
    """Personal data linked to a Django account during account registration."""

    dni_nie: str
    first_name: str
    last_name: str
    date_of_birth: date
    address: str = ""
    phone: str = ""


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
