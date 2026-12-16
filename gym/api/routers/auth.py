"""JWT authentication for the Gym REST API."""

# from datetime import datetime, timedelta, timezone

# import jwt
# from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from ninja import Router, Status
from ninja.errors import HttpError

from api.auth import _create_token
from api.models import Person
from api.schemas.auth import LoginIn, RegisterIn, TokenOut
from api.validators import normalize_dni_nie


# def _create_token(user_id: int) -> str:
#     """Create token

#     Args:
#         user_id (int): User ID

#     Returns:
#         str: Token created
#     """
#     payload = {
#         "user_id": user_id,
#         "exp": datetime.now(timezone.utc) + timedelta(hours=24),
#     }
#     return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


router = Router(tags=["Auth"])


@router.post("/login", auth=None, response=TokenOut)
def login(request, data: LoginIn):
    """Login for Users

    Args:
        request (object): Request for User login
        request (_type_): _description_
        data (LoginIn): Login Schema

    Raises:
        HttpError: HTTP error raised

    Returns:
        TokenOut: Token Schema generated
    """
    user = authenticate(username=data.username, password=data.password)
    if not user:
        raise HttpError(401, "Invalid credentials")
    return TokenOut(access_token=_create_token(user.pk))


@router.post("/register", auth=None, response=TokenOut)
def register(request, data: RegisterIn):
    """Register a User and optionally create a new Person record.

    Args:
        request (object): Request for register a User
        data (RegisterIn): Register Schema with optional personal data.

    Raises:
        HttpError: HTTP error raised

    Returns:
        TokenOut: Token Schema generated
    """
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, "Username already exists")

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=data.username,
                email=data.email,
                password=data.password,
            )

            if data.person is not None:
                dni_nie = normalize_dni_nie(data.person.dni_nie)
                if Person.objects.filter(dni_nie=dni_nie).exists():
                    raise HttpError(
                        409,
                        "Person already exists. Log in or contact reception.",
                    )
                Person.objects.create(
                    user=user,
                    dni_nie=dni_nie,
                    first_name=data.person.first_name,
                    last_name=data.person.last_name,
                    date_of_birth=data.person.date_of_birth,
                    address=data.person.address,
                    email=data.email,
                    phone=data.person.phone,
                )
    except IntegrityError:
        raise HttpError(
            409,
            "The account or person record conflicts with an existing record.",
        )

    return TokenOut(access_token=_create_token(user.pk))


@router.post("/link-person", response={204: None})
def link_person(request, data: RegisterIn):
    """Link a new account without issuing a token to the operator."""
    if not request.auth.has_perm("api.change_person"):
        raise HttpError(403, "Permission to change a person is required.")
    if data.person is None:
        raise HttpError(400, "Person data is required.")

    dni_nie = normalize_dni_nie(data.person.dni_nie)
    try:
        with transaction.atomic():
            person = Person.objects.select_for_update().filter(dni_nie=dni_nie).first()
            if person is None:
                raise HttpError(404, "Person not found.")
            if person.user_id is not None:
                raise HttpError(409, "This person already has an account.")
            if person.email.casefold() != data.email.casefold():
                raise HttpError(409, "The email must match the existing person record.")
            if User.objects.filter(username=data.username).exists():
                raise HttpError(400, "Username already exists")

            person.user = User.objects.create_user(
                username=data.username,
                email=data.email,
                password=data.password,
            )
            person.save(update_fields=["user"])
    except IntegrityError:
        raise HttpError(
            409,
            "The account or person record conflicts with an existing record.",
        )

    return Status(204, None)
