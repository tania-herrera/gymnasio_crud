from datetime import date
from typing import Optional

from ninja import Schema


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
