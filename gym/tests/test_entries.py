"""Unit and integration tests for US-14: Member lookup by NIF/NIE and entry log."""

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import Company, Member, MemberEntry, Person, Venue


@pytest.fixture
def auth_headers(db):
    """Create an authenticated receptionist user and return Bearer JWT headers."""
    staff = User.objects.create_user(
        username="receptionist_1",
        email="reception@gym.test",
        password="TestPassword123",
    )
    token = _create_token(staff.pk)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api_client():
    """Return a Ninja TestClient bound to the main API router."""
    return TestClient(api)


@pytest.fixture
def gym_setup(db):
    """Create a company, active/inactive venues, and active/inactive members."""
    company = Company.objects.create(name="Gym Corp SL", tax_id="B87654321")
    active_venue = Venue.objects.create(
        company=company, name="Madrid Norte", status=True
    )
    inactive_venue = Venue.objects.create(
        company=company, name="Madrid Cerrado", status=False
    )

    active_person = Person.objects.create(
        dni_nie="87654321X",
        first_name="Carlos",
        last_name="Ruiz",
        email="carlos@gym.test",
    )
    active_member = Member.objects.create(
        person=active_person, venue=active_venue, status=True
    )

    inactive_person = Person.objects.create(
        dni_nie="11223344A",
        first_name="Elena",
        last_name="Navarro",
        email="elena@gym.test",
    )
    inactive_member = Member.objects.create(
        person=inactive_person, venue=active_venue, status=False
    )

    return {
        "active_venue": active_venue,
        "inactive_venue": inactive_venue,
        "active_member": active_member,
        "inactive_member": inactive_member,
    }


@pytest.mark.django_db
def test_find_member_by_dni_normalizes_input_and_returns_404(
    api_client, auth_headers, gym_setup
):
    """Lookup by NIF/NIE handles whitespace/lowercase and returns 404 if missing."""
    response = api_client.get("/members/by-dni/ 87654321x ", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == gym_setup["active_member"].id
    assert data["dni_nie"] == "87654321X"
    assert data["status"] is True

    missing = api_client.get("/members/by-dni/00000000T", headers=auth_headers)
    assert missing.status_code == 404


@pytest.mark.django_db
def test_register_entry_requires_authentication(api_client, gym_setup):
    """Unauthenticated requests to register entry must return 401."""
    response = api_client.post(
        "/entries/",
        json={
            "dni_nie": "87654321X",
            "venue_id": gym_setup["active_venue"].id,
        },
    )
    assert response.status_code == 401


@pytest.mark.django_db
def test_register_entry_success_for_active_member(api_client, auth_headers, gym_setup):
    """Active member entering an active venue creates a MemberEntry (201)."""
    venue = gym_setup["active_venue"]
    member = gym_setup["active_member"]

    response = api_client.post(
        "/entries/",
        json={"dni_nie": "87654321x", "venue_id": venue.id},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["member_id"] == member.id
    assert data["venue_id"] == venue.id
    assert data["dni_nie"] == "87654321X"
    assert "entry_datetime" in data
    assert MemberEntry.objects.filter(member=member, venue=venue).count() == 1


@pytest.mark.django_db
def test_register_entry_denied_for_inactive_member_or_venue(
    api_client, auth_headers, gym_setup
):
    """Inactive member or inactive venue must return 403 and log no entry."""
    active_venue = gym_setup["active_venue"]
    inactive_venue = gym_setup["inactive_venue"]
    inactive_member = gym_setup["inactive_member"]

    resp_member = api_client.post(
        "/entries/",
        json={"dni_nie": "11223344A", "venue_id": active_venue.id},
        headers=auth_headers,
    )
    assert resp_member.status_code == 403
    assert MemberEntry.objects.filter(member=inactive_member).count() == 0

    resp_venue = api_client.post(
        "/entries/",
        json={"dni_nie": "87654321X", "venue_id": inactive_venue.id},
        headers=auth_headers,
    )
    assert resp_venue.status_code == 403


@pytest.mark.django_db
def test_register_entry_returns_404_for_missing_member_or_venue(
    api_client, auth_headers, gym_setup
):
    """Non-existent DNI/NIE or venue_id must return 404 Not Found."""
    resp_missing_dni = api_client.post(
        "/entries/",
        json={
            "dni_nie": "99999999R",
            "venue_id": gym_setup["active_venue"].id,
        },
        headers=auth_headers,
    )
    assert resp_missing_dni.status_code == 404

    resp_missing_venue = api_client.post(
        "/entries/",
        json={"dni_nie": "87654321X", "venue_id": 999999},
        headers=auth_headers,
    )
    assert resp_missing_venue.status_code == 404
