"""Company API tests."""

import pytest
from django.db.utils import IntegrityError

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


def test_create_company(client, auth_headers):
    """POST /company/ creates a new company and returns 201."""
    response = client.post("/company/", json=COMPANY_PAYLOAD, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == COMPANY_PAYLOAD["name"]
    assert data["tax_id"] == COMPANY_PAYLOAD["tax_id"]
    assert Company.objects.count() == 1


def test_get_company(client, auth_headers, company):
    """GET /company/{id} returns the company."""
    response = client.get(f"/company/{company.pk}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == company.name


def test_get_company_not_found(client, auth_headers):
    """GET /company/{id} returns 404 for a non-existent company."""
    response = client.get("/company/999", headers=auth_headers)
    assert response.status_code == 404


def test_update_company(client, auth_headers, company):
    """PUT /company/{id} updates the company and returns updated data."""
    payload = {**COMPANY_PAYLOAD, "name": "Updated Company S.L."}
    response = client.put(f"/company/{company.pk}", json=payload, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Company S.L."
    company.refresh_from_db()
    assert company.name == "Updated Company S.L."


# def test_delete_company(client, auth_headers, company):
#     """DELETE /company/{id} sets status to False (soft delete) and returns 204."""
#     response = client.delete(f"/company/{company.pk}", headers=auth_headers)
#     assert response.status_code == 204
#     company.refresh_from_db()
#     assert company.status is False
#     assert Company.objects.count() == 1


def test_create_company_duplicate_tax_id(client, auth_headers, company):
    """POST /company/ with a duplicate tax_id raises an integrity error."""
    with pytest.raises(IntegrityError):
        client.post("/company/", json=COMPANY_PAYLOAD, headers=auth_headers)
