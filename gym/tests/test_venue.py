"""Venue API tests."""

import pytest

from api.models import Company, Venue


COMPANY_PAYLOAD = {
    "name": "Test Company S.L.",
    "tax_id": "A12345674",
    "address": "Calle Mayor 1",
    "city": "Madrid",
    "province": "M",
    "zip_code": "28001",
    "phone": "+34912345678",
    "email": "test@company.com",
    "website": "https://www.company.com",
    "currency": "EUR",
    "status": True,
}


@pytest.fixture
def company(db):
    return Company.objects.create(**COMPANY_PAYLOAD)


@pytest.fixture
def venue_payload(company):
    return {
        "company_id_id": company.pk,
        "name": "Test Venue",
        "address": "Calle Mayor 2",
        "city": "Madrid",
        "province": "M",
        "zip_code": "28001",
        "email": "test@venue.com",
        "phone": "+34912345679",
        "status": True,
    }


@pytest.fixture
def venue(venue_payload, company):
    return Venue.objects.create(
        company_id=company,
        name=venue_payload["name"],
        address=venue_payload["address"],
        city=venue_payload["city"],
        province=venue_payload["province"],
        zip_code=venue_payload["zip_code"],
        email=venue_payload["email"],
        phone=venue_payload["phone"],
        status=venue_payload["status"],
    )


def test_list_venues_empty(client, auth_headers):
    """GET /venues/ returns an empty list when no venues exist."""
    response = client.get("/venues/", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


def test_list_venues(client, auth_headers, venue):
    """GET /venues/ returns all venues."""
    response = client.get("/venues/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == venue.name


def test_create_venue(client, auth_headers, venue_payload):
    """POST /venues/ creates a new venue and returns 201."""
    response = client.post("/venues/", json=venue_payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == venue_payload["name"]
    assert Venue.objects.count() == 1


def test_get_venue(client, auth_headers, venue):
    """GET /venues/{id} returns the venue."""
    response = client.get(f"/venues/{venue.pk}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == venue.name


def test_get_venue_not_found(client, auth_headers):
    """GET /venues/{id} returns 404 for a non-existent venue."""
    response = client.get("/venues/999", headers=auth_headers)
    assert response.status_code == 404


def test_update_venue(client, auth_headers, venue, venue_payload):
    """PUT /venues/{id} updates the venue and returns updated data."""
    payload = {**venue_payload, "name": "Updated Venue"}
    response = client.put(f"/venues/{venue.pk}", json=payload, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Venue"
    venue.refresh_from_db()
    assert venue.name == "Updated Venue"


def test_delete_venue(client, auth_headers, venue):
    """DELETE /venues/{id} sets status to False (soft delete) and returns 204."""
    response = client.delete(f"/venues/{venue.pk}", headers=auth_headers)
    assert response.status_code == 204
    venue.refresh_from_db()
    assert venue.status is False
    assert Venue.objects.count() == 1
