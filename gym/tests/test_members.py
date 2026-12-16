"""Member API tests."""

import pytest
from django.contrib.auth.models import User

from api.models import Company, Member, Person, Venue


@pytest.fixture
def company(db):
    return Company.objects.create(
        name="Test Company S.L.",
        tax_id="A12345674",
        address="Calle Mayor 1",
        city="Madrid",
        province="M",
        zip_code="28001",
        phone="+34912345678",
        email="test@company.com",
        website="https://www.company.com",
        currency="EUR",
        status=True,
    )


@pytest.fixture
def venue(company):
    return Venue.objects.create(
        company_id=company,
        name="Test Venue",
        address="Calle Mayor 2",
        city="Madrid",
        province="M",
        zip_code="28001",
        email="test@venue.com",
        phone="+34912345679",
        status=True,
    )


@pytest.fixture
def member_payload(venue):
    return {
        "venue_id": venue.pk,
        "dni_nie": "12345678z",
        "first_name": "Laura",
        "last_name": "García López",
        "date_of_birth": "1995-04-20",
        "address": "Avenida de América 10",
        "email": "laura.garcia@example.com",
        "phone": "+34600111222",
    }


@pytest.fixture
def member(venue):
    person = Person.objects.create(
        dni_nie="87654321X",
        first_name="Carlos",
        last_name="Pérez",
        date_of_birth="1990-01-15",
        address="Calle Alcalá 50",
        email="carlos.perez@example.com",
        phone="+34600333444",
    )
    linked_user = User.objects.create_user(
        username="carlos_member",
        email="carlos.perez@example.com",
        password="secret",
    )
    return Member.objects.create(person=person, venue=venue, user=linked_user)


def test_create_member(client, auth_headers, venue, member_payload):
    """POST /members/ creates Person and Member and returns 201."""
    response = client.post("/members/", json=member_payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["venue"] == venue.pk
    assert data["status"] is True
    assert Member.objects.count() == 1
    assert Person.objects.filter(dni_nie="12345678Z").exists()


def test_create_member_invalid_venue(client, auth_headers, member_payload):
    """POST /members/ returns 400 when venue does not exist."""
    payload = {**member_payload, "venue_id": 999}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 400


def test_create_member_duplicate_dni(client, auth_headers, member, member_payload):
    """POST /members/ returns 409 when DNI/NIE already exists."""
    payload = {**member_payload, "dni_nie": member.person.dni_nie}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 409


def test_get_member(client, auth_headers, member):
    """GET /members/{id} returns member detail including person data."""
    response = client.get(f"/members/{member.pk}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == member.pk
    assert data["status"] is True
    assert data["person"]["dni_nie"] == member.person.dni_nie


def test_list_members(client, auth_headers, member):
    """GET /members/ returns paginated list of members."""
    response = client.get("/members/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    assert data["items"][0]["id"] == member.pk


def test_update_member(client, auth_headers, member):
    """PATCH /members/{id} updates person fields and returns member detail."""
    response = client.patch(
        f"/members/{member.pk}",
        json={"first_name": "Carlos Alberto"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["person"]["first_name"] == "Carlos Alberto"
    member.person.refresh_from_db()
    assert member.person.first_name == "Carlos Alberto"


def test_deactivate_member(client, auth_headers, member):
    """PATCH /members/{id}/deactivate sets member status to False without disabling user."""
    response = client.patch(f"/members/{member.pk}/deactivate", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == member.pk
    assert data["status"] is False
    member.refresh_from_db()
    member.user.refresh_from_db()
    assert member.status is False
    assert member.user.is_active is True

    # Idempotent second call
    second_response = client.patch(
        f"/members/{member.pk}/deactivate", headers=auth_headers
    )
    assert second_response.status_code == 200
    assert second_response.json()["status"] is False


def test_deactivate_member_not_found(client, auth_headers):
    """PATCH /members/{id}/deactivate returns 404 when member does not exist."""
    response = client.patch("/members/999/deactivate", headers=auth_headers)
    assert response.status_code == 404
