"""Tests for account registration and authentication flows."""

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.models import Person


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


@pytest.mark.django_db
def test_register_links_existing_person_without_account(client):
    person = Person.objects.create(
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )

    response = client.post("/auth/register", json=registration_payload())

    assert response.status_code == 200
    person.refresh_from_db()
    user = User.objects.get(username="member1")
    assert person.user_id == user.id
    assert person.first_name == "Ana"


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


@pytest.mark.django_db
def test_register_rejects_email_mismatch_when_linking_person(client):
    Person.objects.create(
        dni_nie="12345678Z",
        first_name="Ana",
        last_name="Garcia",
        date_of_birth="1995-05-12",
        email="ana@example.com",
    )
    payload = registration_payload(email="different@example.com")

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 409
    assert User.objects.count() == 0
    assert Person.objects.get().user_id is None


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
