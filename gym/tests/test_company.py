"""Company API tests."""

import pytest

from api.models import Company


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


# --- List ---


def test_list_companies_empty(client, auth_headers):
    """GET /company/ returns an empty list when no companies exist."""
    response = client.get("/company/", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


def test_list_companies(client, auth_headers, company):
    """GET /company/ returns all companies."""
    response = client.get("/company/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == COMPANY_PAYLOAD["name"]
    assert data[0]["tax_id"] == COMPANY_PAYLOAD["tax_id"]


def test_list_companies_unauthenticated(client):
    """GET /company/ returns 401 without authentication."""
    response = client.get("/company/")
    assert response.status_code == 401


# --- Create ---


def test_create_company(client, auth_headers):
    """POST /company/ creates a new company and returns 201."""
    response = client.post("/company/", json=COMPANY_PAYLOAD, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == COMPANY_PAYLOAD["name"]
    assert data["tax_id"] == COMPANY_PAYLOAD["tax_id"]
    assert data["city"] == COMPANY_PAYLOAD["city"]
    assert data["province"] == COMPANY_PAYLOAD["province"]
    assert data["email"] == COMPANY_PAYLOAD["email"]
    assert data["currency"] == COMPANY_PAYLOAD["currency"]
    assert data["status"] is True
    assert "id" in data
    assert Company.objects.count() == 1


def test_create_company_when_already_exists(client, auth_headers, company):
    """POST /company/ returns 400 when a company already exists."""
    payload = {**COMPANY_PAYLOAD, "tax_id": "B98765432"}
    response = client.post("/company/", json=payload, headers=auth_headers)
    assert response.status_code == 400


def test_create_company_missing_required_field(client, auth_headers):
    """POST /company/ returns 422 when a required field is missing."""
    payload = {k: v for k, v in COMPANY_PAYLOAD.items() if k not in ("name", "tax_id")}
    response = client.post("/company/", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_create_company_unauthenticated(client):
    """POST /company/ returns 401 without authentication."""
    response = client.post("/company/", json=COMPANY_PAYLOAD)
    assert response.status_code == 401


# --- Get ---


def test_get_company(client, auth_headers, company):
    """GET /company/{id} returns the company with all fields."""
    response = client.get(f"/company/{company.pk}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == company.pk
    assert data["name"] == company.name
    assert data["tax_id"] == company.tax_id
    assert data["address"] == company.address
    assert data["city"] == company.city
    assert data["province"] == company.province
    assert data["status"] is True


def test_get_company_not_found(client, auth_headers):
    """GET /company/{id} returns 404 for a non-existent company."""
    response = client.get("/company/999", headers=auth_headers)
    assert response.status_code == 404


def test_get_company_unauthenticated(client, company):
    """GET /company/{id} returns 401 without authentication."""
    response = client.get(f"/company/{company.pk}")
    assert response.status_code == 401


# --- Update ---


def test_update_company(client, auth_headers, company):
    """PUT /company/{id} updates the company and returns updated data."""
    payload = {**COMPANY_PAYLOAD, "name": "Updated Company S.L.", "city": "Barcelona"}
    response = client.put(f"/company/{company.pk}", json=payload, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Company S.L."
    assert data["city"] == "Barcelona"
    company.refresh_from_db()
    assert company.name == "Updated Company S.L."
    assert company.city == "Barcelona"


def test_update_company_not_found(client, auth_headers):
    """PUT /company/{id} returns 404 for a non-existent company."""
    response = client.put("/company/999", json=COMPANY_PAYLOAD, headers=auth_headers)
    assert response.status_code == 404


def test_update_company_unauthenticated(client, company):
    """PUT /company/{id} returns 401 without authentication."""
    response = client.put(f"/company/{company.pk}", json=COMPANY_PAYLOAD)
    assert response.status_code == 401


# --- Delete (soft) ---


def test_delete_company(client, auth_headers, company):
    """DELETE /company/{id} sets status to False (soft delete) and returns 204."""
    response = client.delete(f"/company/{company.pk}", headers=auth_headers)
    assert response.status_code == 204
    company.refresh_from_db()
    assert company.status is False
    assert Company.objects.count() == 1


def test_delete_company_not_found(client, auth_headers):
    """DELETE /company/{id} returns 404 for a non-existent company."""
    response = client.delete("/company/999", headers=auth_headers)
    assert response.status_code == 404


def test_delete_company_unauthenticated(client, company):
    """DELETE /company/{id} returns 401 without authentication."""
    response = client.delete(f"/company/{company.pk}")
    assert response.status_code == 401
