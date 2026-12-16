"""Member API tests."""

import pytest
from django.contrib.auth.models import User

from api.models import Company, Member, Person, Venue


@pytest.fixture
def company(db):
    """Fixture to create a company for testing."""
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
    """Fixture to create a venue for testing."""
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
    """Fixture to provide a sample payload for creating a member."""
    return {
        "venue_id": venue.pk,
        "dni_nie": "87654321X",
        "first_name": "Laura",
        "last_name": "García López",
        "date_of_birth": "1995-04-20",
        "address": "Avenida de América 10",
        "email": "laura.garcia@example.com",
        "phone": "+34600111222",
    }


@pytest.fixture
def member(venue, db):
    """Fixture to create a member for testing."""
    user = User.objects.create_user(username="ana_member", email="ana@example.com")
    person = Person.objects.create(
        user=user,
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        address="Calle Alcalá 50",
        email="ana@example.com",
        phone="+34600333444",
    )
    return Member.objects.create(person=person, venue=venue)


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


def test_create_member(client, auth_headers, venue, member_payload):
    """POST /members/ creates Person and Member and returns 201."""
    response = client.post("/members/", json=member_payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["venue_id"] == venue.pk
    assert data["status"] is True
    assert Member.objects.count() == 1
    assert Person.objects.filter(dni_nie="87654321X").exists()


def test_create_member_invalid_venue(client, auth_headers, member_payload):
    """POST /members/ returns 400 when venue does not exist."""
    payload = {**member_payload, "venue_id": 999}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 400


def test_create_member_existing_person_returns_idempotent(
    client, auth_headers, member, member_payload
):
    """POST /members/ with the DNI of an existing member returns 200 and the existing member."""
    payload = {**member_payload, "dni_nie": member.person.dni_nie}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == member.pk


def test_create_member_missing_required_field(client, auth_headers, member_payload):
    """POST /members/ returns 422 when a required field is missing."""
    payload = {k: v for k, v in member_payload.items() if k != "first_name"}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_create_member_unauthenticated(client, member_payload):
    """POST /members/ returns 401 when unauthenticated."""
    response = client.post("/members/", json=member_payload)
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Get
# ---------------------------------------------------------------------------


def test_get_member(client, auth_headers, member):
    """GET /members/{id} returns Person and Member data."""
    response = client.get(f"/members/{member.pk}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == member.pk
    assert data["status"] is True
    assert data["person"]["dni_nie"] == member.person.dni_nie


def test_get_member_not_found(client, auth_headers):
    """GET /members/{id} returns 404 when member does not exist."""
    response = client.get("/members/9999", headers=auth_headers)
    assert response.status_code == 404


def test_get_member_unauthenticated(client, member):
    """GET /members/{id} returns 401 when unauthenticated."""
    response = client.get(f"/members/{member.pk}")
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------


def test_list_members_empty(client, auth_headers, db):
    """GET /members/ returns paginated list of members."""
    response = client.get("/members/", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_list_members(client, auth_headers, member):
    """GET /members/ returns paginated list of members."""
    response = client.get("/members/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    assert data["items"][0]["id"] == member.pk


def test_list_members_unauthenticated(client, db):
    """GET /members/ returns 401 when unauthenticated."""
    response = client.get("/members/")
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


def test_update_member(client, auth_headers, member):
    """PATCH /members/{id} updates Person and returns 200."""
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


def test_update_member_not_found(client, auth_headers, db):
    """PATCH /members/{id} returns 404 when member does not exist."""
    response = client.patch(
        "/members/9999", json={"first_name": "X"}, headers=auth_headers
    )
    assert response.status_code == 404


def test_update_member_invalid_venue(client, auth_headers, member):
    """PATCH /members/{id} returns 400 when venue does not exist."""
    response = client.patch(
        f"/members/{member.pk}", json={"venue_id": 9999}, headers=auth_headers
    )
    assert response.status_code == 400


def test_update_member_duplicate_dni(client, auth_headers, member, venue):
    """The DNI/NIE of another member cannot be used."""
    other_user = User.objects.create_user(
        username="luis_member", email="luis@example.com"
    )
    other_person = Person.objects.create(
        user=other_user,
        dni_nie="87654321X",
        first_name="Luis",
        last_name="Perez",
        date_of_birth="1990-01-01",
        email="luis@example.com",
    )
    Member.objects.create(person=other_person, venue=venue)
    response = client.patch(
        f"/members/{member.pk}",
        json={"dni_nie": "87654321X"},
        headers=auth_headers,
    )
    assert response.status_code == 409


def test_update_member_same_dni_allowed(client, auth_headers, member):
    """Sending its own DNI/NIE is not a duplicate."""
    response = client.patch(
        f"/members/{member.pk}",
        json={"dni_nie": member.person.dni_nie},
        headers=auth_headers,
    )
    assert response.status_code == 200


def test_update_member_unauthenticated(client, member):
    """PATCH /members/{id} returns 401 when unauthenticated."""
    response = client.patch(f"/members/{member.pk}", json={"first_name": "X"})
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Deactivate
# ---------------------------------------------------------------------------


def test_deactivate_member(client, auth_headers, member):
    """PATCH /members/{id}/deactivate sets status to False."""
    response = client.patch(f"/members/{member.pk}/deactivate", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == member.pk
    assert data["status"] is False
    member.refresh_from_db()
    assert member.status is False


def test_deactivate_member_idempotent(client, auth_headers, member):
    """PATCH /members/{id}/deactivate is idempotent."""
    client.patch(f"/members/{member.pk}/deactivate", headers=auth_headers)
    second = client.patch(f"/members/{member.pk}/deactivate", headers=auth_headers)
    assert second.status_code == 200
    assert second.json()["status"] is False


def test_deactivate_member_not_found(client, auth_headers, db):
    """PATCH /members/{id}/deactivate returns 404 when member does not exist."""
    response = client.patch("/members/9999/deactivate", headers=auth_headers)
    assert response.status_code == 404


def test_deactivate_member_unauthenticated(client, member):
    """PATCH /members/{id}/deactivate returns 401 when unauthenticated."""
    response = client.patch(f"/members/{member.pk}/deactivate")
    assert response.status_code == 401
