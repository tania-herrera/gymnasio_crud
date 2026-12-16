from datetime import date
from typing import Optional
from api.schemas.persons import PersonOut
from api.models import Member
from ninja import (
    ModelSchema,
    Schema,
)  # ModelSchema used by MemberSchema, MemberDetailOut, MemberListOut
from pydantic import Field


class MemberCreateIn(Schema):
    """Schema for creating a Member.

    When the Person already exists and has a user account, only dni_nie and
    venue_id are required. The remaining fields are needed only when creating
    a new Person inline.
    """

    dni_nie: str
    venue_id: int
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    date_of_birth: Optional[date] = None
    address: str = Field(default="", max_length=255)
    email: Optional[str] = Field(default=None, min_length=1, max_length=254)
    phone: str = Field(default="", max_length=30)


class MemberSchema(ModelSchema):
    """Member Schema for create responses."""

    person_id: int
    venue_id: int

    class Meta:
        model = Member
        fields = ["id", "status"]


class MemberDetailOut(ModelSchema):
    """Member Detail Output Schema"""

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
    """Member List Output Schema"""

    class Meta:
        model = Member
        fields = "__all__"


class ErrorResponse(Schema):
    """Standard error detail Response Schema"""

    detail: str
