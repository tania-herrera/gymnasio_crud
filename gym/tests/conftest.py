"""Shared fixtures for the gym API tests."""

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token


@pytest.fixture
def client():
    return TestClient(api)


@pytest.fixture
def user(db):
    return User.objects.create_user(username="testuser", password="testpass123")


@pytest.fixture
def auth_headers(user):
    token = _create_token(user.pk)
    return {"Authorization": f"Bearer {token}"}
