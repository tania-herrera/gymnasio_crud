"""Tests for account registration and authentication flows."""

import pytest
from django.contrib.auth.models import Permission, User
from django.db import IntegrityError
from ninja.testing import TestClient

from api.api import api
from api.models import Company, Member, Person, Venue


@pytest.fixture
def client():
    return TestClient(api)


def registration_payload(username="member1", email="ana@example.com"):
    return {
        "username": username,
        "email": email,
        "password": "strong-test-password",
        "person": {
            "dni_nie": "12345678Z",
            "first_name": "Ana",
            "last_name": "Garcia",
            "date_of_birth": "1995-05-12",
        },
    }


@pytest.mark.django_db
def test_register_creates_account_and_person(client):
    response = client.post("/auth/register", json=registration_payload())

    assert response.status_code == 200
    user = User.objects.get(username="member1")
    person = Person.objects.get(dni_nie="12345678Z")
    assert person.user_id == user.id
    assert person.email == user.email
    assert response.json()["access_token"]


@pytest.fixture
def unlinked(db):
    return Person.objects.create(
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )


@pytest.fixture
def operator_headers(user, auth_headers):
    permission = Permission.objects.get(
        content_type__app_label="api", codename="change_person"
    )
    user.user_permissions.add(permission)
    return auth_headers


def test_public_registration_cannot_link_existing_person(client, unlinked):
    response = client.post("/auth/register", json=registration_payload())
    assert response.status_code == 409
    assert not User.objects.exists()
    unlinked.refresh_from_db()
    assert unlinked.user_id is None


def test_link_person_requires_authentication(client, unlinked):
    response = client.post("/auth/link-person", json=registration_payload())
    assert response.status_code == 401
    assert not User.objects.exists()
    unlinked.refresh_from_db()
    assert unlinked.user_id is None


def test_public_account_cannot_grant_itself_permission(client, unlinked):
    payload = registration_payload(username="ordinary", email="other@example.com")
    payload.pop("person")
    payload.update(is_superuser=True, user_permissions=["api.change_person"])
    registration = client.post("/auth/register", json=payload)
    assert registration.status_code == 200
    assert not User.objects.get().has_perm("api.change_person")
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    response = client.post(
        "/auth/link-person", json=registration_payload(), headers=headers
    )
    assert response.status_code == 403
    assert User.objects.count() == 1
    unlinked.refresh_from_db()
    assert unlinked.user_id is None


def test_operator_links_then_registers_member(client, unlinked, user, operator_headers):
    company = Company.objects.create(name="Gym Company", tax_id="B12345678")
    venue = Venue.objects.create(company_id=company, name="Main Venue")
    payload = registration_payload(email="ANA@example.com")
    payload["person"]["first_name"] = "Ignored"
    response = client.post("/auth/link-person", json=payload, headers=operator_headers)
    assert response.status_code == 204
    assert response.content == b""
    unlinked.refresh_from_db()
    assert unlinked.user.username == "member1"
    assert unlinked.user_id != user.pk
    assert unlinked.first_name == "Ana"
    assert unlinked.email == "ana@example.com"
    assert not unlinked.user.has_perm("api.change_person")
    repeat = client.post("/auth/link-person", json=payload, headers=operator_headers)
    assert repeat.status_code == 409
    assert User.objects.count() == 2

    member_data = {"dni_nie": unlinked.dni_nie, "venue_id": venue.pk}
    for status in (201, 200):
        result = client.post("/members/", json=member_data, headers=operator_headers)
        assert result.status_code == status
    assert Member.objects.get().person.user_id == unlinked.user_id
    assert not Person.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_register_rejects_person_already_linked_to_another_account(client):
    existing_user = User.objects.create_user(
        username="existing-account",
        email="ana@example.com",
        password="old-password",
    )
    Person.objects.create(
        user=existing_user,
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )

    response = client.post("/auth/register", json=registration_payload())

    assert response.status_code == 409
    assert User.objects.count() == 1


@pytest.mark.parametrize(
    ("case", "status"),
    [("missing", 400), ("unknown", 404), ("email", 409), ("duplicate", 400)],
)
def test_link_rejection_is_atomic(
    client, unlinked, user, operator_headers, case, status
):
    payload = registration_payload()
    if case == "missing":
        payload.pop("person")
    elif case == "unknown":
        payload["person"]["dni_nie"] = "87654321X"
    elif case == "email":
        payload["email"] = "other@example.com"
    else:
        payload["username"] = user.username

    before = Person.objects.values().get()
    response = client.post("/auth/link-person", json=payload, headers=operator_headers)
    assert response.status_code == status
    assert User.objects.get() == user
    assert Person.objects.values().get() == before


def test_link_rolls_back_after_save(
    client, unlinked, user, operator_headers, monkeypatch
):
    save = Person.save

    def fail_after_save(person, **kwargs):
        save(person, **kwargs)
        raise IntegrityError("Simulated failure after linking")

    monkeypatch.setattr(Person, "save", fail_after_save)
    response = client.post(
        "/auth/link-person", json=registration_payload(), headers=operator_headers
    )
    assert response.status_code == 409
    assert User.objects.get() == user
    unlinked.refresh_from_db()
    assert unlinked.user_id is None


@pytest.mark.django_db
def test_register_without_person_creates_account_only(client):
    payload = {
        "username": "technical-user",
        "email": "technical@example.com",
        "password": "strong-test-password",
    }

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 200
    assert User.objects.filter(username="technical-user").exists()
    assert Person.objects.count() == 0


@pytest.mark.django_db
def test_register_duplicate_username_is_rejected(client):
    payload = {
        "username": "duplicate",
        "email": "duplicate@example.com",
        "password": "strong-test-password",
    }
    first = client.post("/auth/register", json=payload)
    second = client.post("/auth/register", json=payload)

    assert first.status_code == 200
    assert second.status_code == 400
    assert User.objects.filter(username="duplicate").count() == 1
