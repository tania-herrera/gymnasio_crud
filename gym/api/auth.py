"""JWT authentication for the Gym REST API."""

from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from ninja import Router
from ninja.errors import HttpError
from ninja.security import HttpBearer

from .schemas import LoginIn, RegisterIn, TokenOut


class JWTAuth(HttpBearer):
    """JWT Authentication

    Args:
        HttpBearer (object): HTTP authentication scheme that uses security tokens
    """

    def authenticate(self, request, token: str):
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            return User.objects.get(pk=payload["user_id"])
        except (jwt.InvalidTokenError, User.DoesNotExist):
            return None


def _create_token(user_id: int) -> str:
    """Create token

    Args:
        user_id (int): User ID

    Returns:
        str: Token created
    """
    payload = {
        "user_id": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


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
    """Register a User

    Args:
        request (object): Request for register a User
        data (RegisterIn): Register Schema

    Raises:
        HttpError: HTTP error raised

    Returns:
        TokenOut: Token Schema generated
    """
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, "Username already exists")
    user = User.objects.create_user(
        username=data.username,
        email=data.email,
        password=data.password,
    )
    return TokenOut(access_token=_create_token(user.pk))
