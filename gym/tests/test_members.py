"""Unit and integration tests for US-22: Member deactivation."""

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import Company, Member, Person, Venue


@pytest.fixture
def auth_headers(db):
    """Create an authenticated staff user and return Bearer JWT headers."""
    staff = User.objects.create_user(
        username="staff_admin",
        email="staff@gym.test",
        password="TestPassword123",
    )
    token = _create_token(staff.pk)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api_client():
    """Return a Ninja TestClient bound to the main API router."""
    return TestClient(api)


@pytest.fixture
def sample_member(db):
    """Create a complete Company -> Venue -> Person -> Member fixture."""
    company = Company.objects.create(name="Gym Corp SL", tax_id="B12345678")
    venue = Venue.objects.create(company=company, name="Madrid Centro")
    person = Person.objects.create(
        dni_nie="12345678Z",
        first_name="Laura",
        last_name="Gomez",
        email="laura@gym.test",
    )
    member_user = User.objects.create_user(
        username="laura_member",
        email="laura@gym.test",
        password="MemberPassword123",
    )
    return Member.objects.create(
        person=person,
        venue=venue,
        user=member_user,
        status=True,
    )


@pytest.mark.django_db
def test_deactivate_member_requires_authentication(api_client, sample_member):
    """Requests without a Bearer JWT token must return 401."""
    response = api_client.patch(f"/members/{sample_member.id}/deactivate")
    assert response.status_code == 401


@pytest.mark.django_db
def test_deactivate_member_performs_logical_deletion(
    api_client, auth_headers, sample_member
):
    """Deactivating sets status=False without deleting Member, Person, or User."""
    response = api_client.patch(
        f"/members/{sample_member.id}/deactivate", headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == sample_member.id
    assert data["dni_nie"] == "12345678Z"
    assert data["status"] is False

    sample_member.refresh_from_db()
    assert sample_member.status is False
    assert Person.objects.filter(id=sample_member.person_id).exists()

    sample_member.user.refresh_from_db()
    assert sample_member.user.is_active is False


@pytest.mark.django_db
def test_deactivate_member_is_idempotent(api_client, auth_headers, sample_member):
    """Calling deactivate twice on the same member returns 200 both times."""
    for _ in range(2):
        response = api_client.patch(
            f"/members/{sample_member.id}/deactivate", headers=auth_headers
        )
        assert response.status_code == 200
        assert response.json()["status"] is False


@pytest.mark.django_db
def test_deactivate_nonexistent_member_returns_404(api_client, auth_headers):
    """Deactivating a non-existent member ID must return 404 Not Found."""
    response = api_client.patch("/members/999999/deactivate", headers=auth_headers)
    assert response.status_code == 404


@pytest.mark.django_db
def test_get_member_returns_profile_and_404_when_missing(
    api_client, auth_headers, sample_member
):
    """Retrieving an existing member returns 200; missing ID returns 404."""
    ok_resp = api_client.get(f"/members/{sample_member.id}", headers=auth_headers)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["dni_nie"] == "12345678Z"

    missing_resp = api_client.get("/members/999999", headers=auth_headers)
    assert missing_resp.status_code == 404
