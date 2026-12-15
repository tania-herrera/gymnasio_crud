"""Tests for the member endpoints (US-03)."""

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import Company, Member, Person, Venue


@pytest.fixture
def client():
    return TestClient(api)


@pytest.fixture
def auth_headers(db):
    """Authenticated receptionist account used to operate the member endpoint."""
    user = User.objects.create_user(username="receptionist", password="test-pass-123")
    return { "Authorization": f"Bearer {_create_token(user.pk)}" }


@pytest.fixture
def venue(db):
    company = Company.objects.create(name="Gym Company", tax_id="B12345678")
    return Venue.objects.create(company_id=company, name="Main Venue")


@pytest.fixture
def person(db):
    """A person whose own Django account already exists."""
    user = User.objects.create_user(
        username="member-account",
        email="ana@example.com",
        password="member-pass-123",
    )
    return Person.objects.create(
        user=user,
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )


def valid_payload(venue, dni_nie="12345678Z"):
    return {"dni_nie": dni_nie, "venue_id": venue.id}


@pytest.mark.django_db
def test_create_member_valid(client, auth_headers, venue, person):
    """Reception creates the profile using the existing Person, not its own account."""
    response = client.post(
        "/members/", json=valid_payload(venue), headers=auth_headers
    )
    assert response.status_code == 201
    assert response.json()["venue_id"] == venue.id
    assert response.json()["person_id"] == person.id
    assert "user_id" not in response.json()
    assert Person.objects.count() == 1
    assert Member.objects.count() == 1
    member = Member.objects.get()
    assert member.person.user.username == "member-account"
    assert member.person.user.username != "receptionist"


@pytest.mark.django_db
def test_create_member_without_token(client, venue, person):
    """Without a token the endpoint is not accessible."""
    response = client.post("/members/", json=valid_payload(venue))
    assert response.status_code == 401


@pytest.mark.django_db
def test_create_member_missing_dni_nie(client, auth_headers, venue, person):
    """A missing DNI/NIE is rejected by request validation."""
    payload = {"venue_id": venue.id}
    response = client.post("/members/", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_venue_not_found(client, auth_headers, person):
    """A venue that does not exist is rejected and nothing is created."""
    response = client.post(
        "/members/",
        json={"dni_nie": person.dni_nie, "venue_id": 9999},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert Person.objects.count() == 1
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_person_not_found(client, auth_headers, venue):
    """A member cannot be created until its Person has been registered."""
    response = client.post(
        "/members/",
        json=valid_payload(venue, dni_nie="87654321X"),
        headers=auth_headers,
    )
    assert response.status_code == 404
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_person_without_account(client, auth_headers, venue, db):
    """A Person without an account cannot receive a Member profile."""
    person = Person.objects.create(
        dni_nie="87654321X",
        first_name="Luis",
        last_name="Perez",
        date_of_birth="1990-01-01",
        email="luis@example.com",
    )
    response = client.post(
        "/members/",
        json=valid_payload(venue, dni_nie=person.dni_nie),
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert Member.objects.count() == 0


@pytest.mark.django_db
def test_create_member_retry_is_idempotent(client, auth_headers, venue, person):
    """Repeating the same member registration returns the existing profile."""
    first = client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    second = client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert Member.objects.count() == 1


@pytest.mark.django_db
def test_create_member_normalized_dni_retry_is_idempotent(
    client, auth_headers, venue, person
):
    """Different formatting of the same DNI/NIE resolves to the same Person."""
    first = client.post("/members/", json=valid_payload(venue), headers=auth_headers)
    second = client.post(
        "/members/",
        json=valid_payload(venue, dni_nie="1234 5678-z"),
        headers=auth_headers,
    )
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert Member.objects.count() == 1


@pytest.mark.django_db
def test_create_member_existing_profile_other_venue_conflicts(
    client, auth_headers, venue, member
):
    other_company = Company.objects.create(name="Other Company", tax_id="B87654321")
    other_venue = Venue.objects.create(company_id=other_company, name="Other Venue")
    response = client.post(
        "/members/",
        json=valid_payload(venue=other_venue, dni_nie=member.person.dni_nie),
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert Member.objects.count() == 1


@pytest.fixture
def member(venue, db):
    user = User.objects.create_user(
        username="existing-member-account",
        email="ana@example.com",
        password="member-pass-123",
    )
    person = Person.objects.create(
        user=user,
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
    assert "user_id" not in data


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


@pytest.mark.django_db
def test_update_member(client, auth_headers, member):
    """Modifying a field updates the person and keeps the id."""
    response = client.patch(
        f"/members/{member.id}",
        json={"first_name": "Maria"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["id"] == member.id
    assert response.json()["person"]["first_name"] == "Maria"
    member.person.refresh_from_db()
    assert member.person.first_name == "Maria"


@pytest.mark.django_db
def test_update_member_is_idempotent(client, auth_headers, member):
    """Repeating the same update gives the same result."""
    payload = {"phone": "600123456"}
    first = client.patch(f"/members/{member.id}", json=payload, headers=auth_headers)
    second = client.patch(f"/members/{member.id}", json=payload, headers=auth_headers)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert Member.objects.count() == 1


@pytest.mark.django_db
def test_update_member_not_found(client, auth_headers):
    response = client.patch(
        "/members/9999", json={"first_name": "X"}, headers=auth_headers
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_update_member_venue_not_found(client, auth_headers, member):
    response = client.patch(
        f"/members/{member.id}", json={"venue_id": 9999}, headers=auth_headers
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_update_member_duplicate_dni(client, auth_headers, member, venue):
    """The DNI/NIE of another member cannot be used."""
    other_user = User.objects.create_user(
        username="other-member-account",
        email="luis@example.com",
        password="member-pass-123",
    )
    other = Person.objects.create(
        user=other_user,
        dni_nie="87654321X",
        first_name="Luis",
        last_name="Perez",
        date_of_birth="1990-01-01",
        email="luis@example.com",
    )
    Member.objects.create(person=other, venue=venue)
    response = client.patch(
        f"/members/{member.id}",
        json={"dni_nie": "87654321X"},
        headers=auth_headers,
    )
    assert response.status_code == 409


@pytest.mark.django_db
def test_update_member_same_dni_is_allowed(client, auth_headers, member):
    """Sending its own DNI/NIE is not a duplicate."""
    response = client.patch(
        f"/members/{member.id}",
        json={"dni_nie": "12345678Z"},
        headers=auth_headers,
    )
    assert response.status_code == 200


def create_member_with_dni(venue, dni, first_name, status=True):
    user = User.objects.create_user(
        username=f"member-{dni.lower()}",
        email=f"{dni}@example.com",
        password="member-pass-123",
    )
    person = Person.objects.create(
        user=user,
        dni_nie=dni,
        first_name=first_name,
        last_name="Test",
        date_of_birth="1990-01-01",
        email=f"{dni}@example.com",
    )
    return Member.objects.create(person=person, venue=venue, status=status)


@pytest.mark.django_db
def test_member_model_requires_account(venue, db):
    """The model prevents a Member from being saved without a linked account."""
    person = Person.objects.create(
        dni_nie="87654321X",
        first_name="Luis",
        last_name="Perez",
        date_of_birth="1990-01-01",
        email="luis@example.com",
    )
    with pytest.raises(ValidationError):
        Member.objects.create(person=person, venue=venue)


@pytest.mark.django_db
def test_person_cannot_be_unlinked_after_member_exists(member):
    """A Member cannot be left without an account by clearing Person.user."""
    member.person.user = None
    with pytest.raises(ValidationError):
        member.person.save()


@pytest.mark.django_db
def test_list_members_empty(client, auth_headers):
    response = client.get("/members/", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["count"] == 0


@pytest.mark.django_db
def test_list_members_fields(client, auth_headers, venue):
    create_member_with_dni(venue, "11111111A", "Ana")
    response = client.get("/members/", headers=auth_headers)
    item = response.json()["items"][0]
    assert item["first_name"] == "Ana"
    assert item["dni_nie"] == "11111111A"
    assert item["venue_name"] == "Main Venue"


@pytest.mark.django_db
def test_list_members_filter_dni_nie(client, auth_headers, venue):
    create_member_with_dni(venue, "11111111A", "Ana")
    create_member_with_dni(venue, "22222222B", "Luis")
    response = client.get("/members/?dni_nie=22222222b", headers=auth_headers)
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["first_name"] == "Luis"


@pytest.mark.django_db
def test_list_members_filter_first_name(client, auth_headers, venue):
    create_member_with_dni(venue, "11111111A", "Ana")
    create_member_with_dni(venue, "22222222B", "Luis")
    response = client.get("/members/?first_name=lui", headers=auth_headers)
    assert response.json()["count"] == 1


@pytest.mark.django_db
def test_list_members_filter_last_name(client, auth_headers, venue):
    create_member_with_dni(venue, "11111111A", "Ana")
    response = client.get("/members/?last_name=tes", headers=auth_headers)
    assert response.json()["count"] == 1


@pytest.mark.django_db
def test_list_members_filter_venue(client, auth_headers, venue):
    other_company = Company.objects.create(name="Other Company", tax_id="B87654321")
    other = Venue.objects.create(company_id=other_company, name="Other Venue")
    create_member_with_dni(venue, "11111111A", "Ana")
    create_member_with_dni(other, "22222222B", "Luis")
    response = client.get(f"/members/?venue_id={other.id}", headers=auth_headers)
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["venue_name"] == "Other Venue"


@pytest.mark.django_db
def test_list_members_pagination(client, auth_headers, venue):
    for i in range(3):
        create_member_with_dni(venue, f"{i}0000000A", f"Name{i}")
    response = client.get("/members/?limit=2", headers=auth_headers)
    assert response.json()["count"] == 3
    assert len(response.json()["items"]) == 2


@pytest.mark.django_db
def test_list_members_without_token(client):
    response = client.get("/members/")
    assert response.status_code == 401
