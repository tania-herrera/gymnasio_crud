"""JWT authentication for the Gym REST API."""

from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from ninja.security import HttpBearer


class JWTAuth(HttpBearer):
    """JWT Authentication

    Args:
        HttpBearer (object): HTTP authentication scheme that uses security tokens
    """

    def authenticate(self, request, token: str):
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            return User.objects.get(pk=payload["user_id"], is_active=True)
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
