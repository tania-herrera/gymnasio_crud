"""Hello World test"""

import pytest
from ninja.testing import TestClient

from api.api import api


@pytest.fixture
def client():
    return TestClient(api)


def test_hello(client):
    """Hello, World! view."""
    response = client.get("/hello/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello, World!"}


def test_hello_name(client):
    """Hello, {name}! view."""
    response = client.get("/hello/Django")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello, Django!"}
