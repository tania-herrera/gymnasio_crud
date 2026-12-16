from datetime import date
from typing import Optional
from api.schemas.persons import PersonOut
from api.models import Member
from ninja import ModelSchema, Schema
from pydantic import Field


class MemberCreateIn(Schema):
    """Schema for creating a Member along with its Person profile."""

    venue_id: int
    dni_nie: str = Field(..., min_length=1, max_length=20)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=150)
    date_of_birth: date
    address: str = Field(default="", max_length=255)
    email: str = Field(..., min_length=1, max_length=254)
    phone: str = Field(default="", max_length=30)


class MemberSchema(ModelSchema):
    """Member Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    class Meta:
        model = Member
        fields = "__all__"


class MemberDetailOut(ModelSchema):
    """Member Detail Output Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    person: PersonOut

    class Meta:
        model = Member
        fields = "__all__"


class MemberUpdateIn(Schema):
    """Schema for updating a Member and its linked Person profile."""

    venue_id: Optional[int] = None
    dni_nie: Optional[str] = Field(default=None, min_length=1, max_length=20)
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    date_of_birth: Optional[date] = None
    address: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, min_length=1, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=30)


class MemberListOut(ModelSchema):
    """Member List Output Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    class Meta:
        model = Member
        fields = "__all__"


class ErrorResponse(Schema):
    """Standard error detail Response Schema

    Args:
        Schema (object): Parent class for all schemas.
    """

    detail: str
