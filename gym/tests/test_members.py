"""Tests for the member endpoints (US-03)."""

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import Company, Member, Person, Venue


@pytest.fixture
def client():
    return TestClient(api)


@pytest.fixture
def auth_headers(db):
    user = User.objects.create_user(username="tester", password="test-pass-123")
    return {"Authorization": f"Bearer {_create_token(user.pk)}"}


@pytest.fixture
def venue(db):
    company = Company.objects.create(name="Gym Company", tax_id="B12345678")
    return Venue.objects.create(company=company, name="Main Venue")


def valid_payload(venue):
    return {
        "dni_nie": "12345678Z",
        "first_name": "Ana",
        "last_name": "Garcia",
        "date_of_birth": "1995-05-12",
        "email": "ana@example.com",
        "venue_id": venue.id,
    }


@pytest.mark.django_db
def test_create_member_valid(client, auth_headers, venue):
    """A valid request creates a Person and its Member and returns 201."""
    response = client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    assert response.status_code == 201
    assert response.json()["venue_id"] == venue.id
    assert Person.objects.count() == 1
    assert Member.objects.count() == 1
    assert Member.objects.get().person.dni_nie == "12345678Z"


@pytest.mark.django_db
def test_create_member_without_token(client, venue):
    """Without a token the endpoint is not accessible."""
    response = client.post("/members/", json=valid_payload(venue))
    assert response.status_code == 401


@pytest.mark.django_db
def test_create_member_missing_field(client, auth_headers, venue):
    """A required field is missing: the request is rejected."""
    payload = valid_payload(venue)
    del payload["first_name"]
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_invalid_date(client, auth_headers, venue):
    """An invalid date of birth is rejected."""
    payload = valid_payload(venue)
    payload["date_of_birth"] = "not-a-date"
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_venue_not_found(client, auth_headers, venue):
    """A venue that does not exist is rejected and nothing is created."""
    payload = valid_payload(venue)
    payload["venue_id"] = 9999
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 400
    assert Person.objects.count() == 0
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_duplicate_dni(client, auth_headers, venue):
    """The same DNI/NIE cannot be registered twice."""
    client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    response = client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    assert response.status_code == 409
    assert Member.objects.count() == 1


@pytest.mark.django_db
def test_create_member_duplicate_dni_normalized(client, auth_headers, venue):
    """The DNI/NIE is normalized before checking duplicates."""
    client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    payload = valid_payload(venue)
    payload["dni_nie"] = "1234 5678-z"
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 409
    assert Member.objects.count() == 1


@pytest.fixture
def member(venue):
    person = Person.objects.create(
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )
    return Member.objects.create(person=person, venue=venue)


@pytest.mark.django_db
def test_get_member(client, auth_headers, member):
    """An existing member is returned with its personal data."""
    response = client.get(f"/members/{member.id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == member.id
    assert data["person"]["dni_nie"] == "12345678Z"
    assert data["person"]["first_name"] == "Ana"


@pytest.mark.django_db
def test_get_member_not_found(client, auth_headers):
    """A member that does not exist returns 404."""
    response = client.get("/members/9999", headers=auth_headers)
    assert response.status_code == 404


@pytest.mark.django_db
def test_get_member_without_token(client, member):
    """Without a token the endpoint is not accessible."""
    response = client.get(f"/members/{member.id}")
    assert response.status_code == 401
