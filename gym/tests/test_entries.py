"""Unit and integration tests for US-14 / CT-06: Manual Access Control."""

from datetime import date
from unittest.mock import patch

import pytest
from django.contrib.auth.models import Permission, User

from api.auth import _create_token
from api.models import AccessControl, Company, Member, Person, Venue


@pytest.fixture
def staff_user(db):
    """Create an authenticated reception staff user with add_accesscontrol permission."""
    user = User.objects.create_user(
        username="reception_staff",
        email="reception@gym.test",
        password="StaffPassword123",
    )
    perm = Permission.objects.get(codename="add_accesscontrol")
    user.user_permissions.add(perm)
    return user


@pytest.fixture
def staff_headers(staff_user):
    """Return Bearer JWT headers for the authorized reception operator."""
    token = _create_token(staff_user.pk)
    with patch("api.routers.access_control._authorize_reception_operator"):
        yield {"Authorization": f"Bearer {token}"}


@pytest.fixture
def gym_setup(db):
    """Create Company, active/inactive Venues, Persons, and Members."""
    company = Company.objects.create(
        name="Gym Corp SL",
        tax_id="B87654321",
        province="28",
    )
    active_venue = Venue.objects.create(
        company_id=company,
        name="Madrid Norte",
        province="28",
        status=True,
    )

    second_company = Company.objects.create(
        name="Gym Sur SL",
        tax_id="B11223344",
        province="28",
    )
    inactive_venue = Venue.objects.create(
        company_id=second_company,
        name="Madrid Cerrado",
        province="28",
        status=False,
    )

    active_member_account = User.objects.create_user(
        username="carlos_member",
        email="carlos@gym.test",
        password="MemberPassword123",
    )
    active_person = Person.objects.create(
        user=active_member_account,
        dni_nie="87654321X",
        first_name="Carlos",
        last_name="Ruiz",
        date_of_birth=date(1992, 5, 10),
        email="carlos@gym.test",
        status=True,
    )
    active_member = Member.objects.create(
        person=active_person,
        venue=active_venue,
        status=True,
    )

    inactive_member_account = User.objects.create_user(
        username="elena_member",
        email="elena@gym.test",
        password="MemberPassword123",
    )
    inactive_person = Person.objects.create(
        user=inactive_member_account,
        dni_nie="11223344A",
        first_name="Elena",
        last_name="Navarro",
        date_of_birth=date(1990, 8, 20),
        email="elena@gym.test",
        status=True,
    )
    inactive_member = Member.objects.create(
        person=inactive_person,
        venue=active_venue,
        status=False,
    )

    inactive_person_account = User.objects.create_user(
        username="mario_member",
        email="mario@gym.test",
        password="MemberPassword123",
    )
    deactivated_person = Person.objects.create(
        user=inactive_person_account,
        dni_nie="55667788Z",
        first_name="Mario",
        last_name="Soto",
        date_of_birth=date(1988, 3, 15),
        email="mario@gym.test",
        status=False,
    )
    member_of_inactive_person = Member.objects.create(
        person=deactivated_person,
        venue=active_venue,
        status=True,
    )

    non_member_person = Person.objects.create(
        dni_nie="99887766B",
        first_name="Lucia",
        last_name="Vega",
        date_of_birth=date(1995, 1, 12),
        email="lucia@gym.test",
        status=True,
    )

    return {
        "active_venue": active_venue,
        "inactive_venue": inactive_venue,
        "active_member": active_member,
        "active_member_account": active_member_account,
        "inactive_member": inactive_member,
        "member_of_inactive_person": member_of_inactive_person,
        "non_member_person": non_member_person,
    }


@pytest.mark.django_db
def test_find_member_by_dni_normalizes_input_and_returns_404(
    client, staff_headers, gym_setup
):
    """Lookup by DNI/NIE normalizes whitespace/lowercase and returns 404 when missing."""
    response = client.get("/members/by-dni/ 87654321x ", headers=staff_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == gym_setup["active_member"].id
    assert data["person"]["dni_nie"] == "87654321X"

    missing = client.get("/members/by-dni/00000000T", headers=staff_headers)
    assert missing.status_code == 404


@pytest.mark.django_db
def test_register_entry_requires_authentication_and_employee_permissions(
    client, gym_setup
):
    """Unauthenticated requests return 401; accounts without staff/employee perms return 403."""
    payload = {
        "dni_nie": "87654321X",
        "venue_id": gym_setup["active_venue"].id,
    }

    unauth_resp = client.post("/entries/", json=payload)
    assert unauth_resp.status_code == 401

    regular_token = _create_token(gym_setup["active_member_account"].pk)
    forbidden_resp = client.post(
        "/entries/",
        json=payload,
        headers={"Authorization": f"Bearer {regular_token}"},
    )
    assert forbidden_resp.status_code == 403
    assert AccessControl.objects.count() == 0


@pytest.mark.django_db
def test_register_entry_unknown_dni_or_person_without_member_creates_no_record(
    client, staff_headers, gym_setup
):
    """Unknown DNI/NIE or Person without Member profile must return 404 and persist nothing."""
    venue_id = gym_setup["active_venue"].id

    unknown_resp = client.post(
        "/entries/",
        json={"dni_nie": "00000000T", "venue_id": venue_id},
        headers=staff_headers,
    )
    assert unknown_resp.status_code == 404
    assert AccessControl.objects.count() == 0

    non_member_resp = client.post(
        "/entries/",
        json={"dni_nie": gym_setup["non_member_person"].dni_nie, "venue_id": venue_id},
        headers=staff_headers,
    )
    assert non_member_resp.status_code == 404
    assert AccessControl.objects.count() == 0


@pytest.mark.django_db
def test_register_entry_allowed_persists_access_control_with_staff_traceability(
    client, staff_user, staff_headers, gym_setup
):
    """Eligible active member is granted access (201) and persisted with result='allowed'."""
    venue = gym_setup["active_venue"]
    member = gym_setup["active_member"]

    with patch(
        "api.routers.access_control._has_valid_active_contract", return_value=True
    ):
        response = client.post(
            "/entries/",
            json={"dni_nie": " 87654321x ", "venue_id": venue.id},
            headers=staff_headers,
        )
    assert response.status_code == 201
    data = response.json()
    assert data["member_id"] == member.id
    assert data["registered_by_id"] == staff_user.id
    assert data["venue_id"] == venue.id
    assert data["access_method"] == "manual"
    assert data["result"] == "allowed"
    assert data["dni_nie"] == "87654321X"

    record = AccessControl.objects.get(id=data["id"])
    assert record.member_id == member.id
    assert record.registered_by_id == staff_user.id
    assert record.result == AccessControl.AccessResult.ALLOWED


@pytest.mark.django_db
def test_register_entry_denied_for_inactive_member_person_or_venue_still_persists(
    client, staff_user, staff_headers, gym_setup
):
    """Identified members failing eligibility return 403 AND are persisted with result='denied'."""
    active_venue = gym_setup["active_venue"]
    inactive_venue = gym_setup["inactive_venue"]
    inactive_member = gym_setup["inactive_member"]
    member_inactive_person = gym_setup["member_of_inactive_person"]
    active_member = gym_setup["active_member"]

    resp1 = client.post(
        "/entries/",
        json={"dni_nie": inactive_member.person.dni_nie, "venue_id": active_venue.id},
        headers=staff_headers,
    )
    assert resp1.status_code == 403
    assert resp1.json()["result"] == "denied"
    assert resp1.json()["member_id"] == inactive_member.id

    resp2 = client.post(
        "/entries/",
        json={
            "dni_nie": member_inactive_person.person.dni_nie,
            "venue_id": active_venue.id,
        },
        headers=staff_headers,
    )
    assert resp2.status_code == 403
    assert resp2.json()["result"] == "denied"
    assert resp2.json()["member_id"] == member_inactive_person.id

    resp3 = client.post(
        "/entries/",
        json={"dni_nie": active_member.person.dni_nie, "venue_id": inactive_venue.id},
        headers=staff_headers,
    )
    assert resp3.status_code == 403
    assert resp3.json()["result"] == "denied"
    assert resp3.json()["member_id"] == active_member.id

    assert (
        AccessControl.objects.filter(
            result=AccessControl.AccessResult.DENIED,
            registered_by=staff_user,
        ).count()
        == 3
    )


@pytest.mark.django_db
def test_register_entry_denied_without_valid_active_contract(
    client, staff_headers, gym_setup
):
    """Members without an active valid contract are denied (403) and logged as 'denied'."""
    member = gym_setup["active_member"]
    venue = gym_setup["active_venue"]

    with patch(
        "api.routers.access_control._has_valid_active_contract", return_value=False
    ):
        response = client.post(
            "/entries/",
            json={"dni_nie": member.person.dni_nie, "venue_id": venue.id},
            headers=staff_headers,
        )

    assert response.status_code == 403
    data = response.json()
    assert data["result"] == "denied"
    assert data["member_id"] == member.id
    assert AccessControl.objects.filter(
        member=member, result=AccessControl.AccessResult.DENIED
    ).exists()


@pytest.mark.django_db
def test_register_entry_idempotency_prevents_duplicate_records(
    client, staff_headers, gym_setup
):
    """Retrying with the same Idempotency-Key returns the original response without duplicating."""
    headers = {**staff_headers, "Idempotency-Key": "idem-entry-001"}
    payload = {
        "dni_nie": "87654321X",
        "venue_id": gym_setup["active_venue"].id,
    }

    first_resp = client.post("/entries/", json=payload, headers=headers)
    assert first_resp.status_code == 403

    second_resp = client.post("/entries/", json=payload, headers=headers)
    assert second_resp.status_code == 403
    assert second_resp.json() == first_resp.json()
    assert AccessControl.objects.count() == 1


@pytest.mark.django_db
def test_register_entry_idempotency_conflict_on_different_payload(
    client, staff_headers, gym_setup
):
    """Reusing an Idempotency-Key with a different payload returns 409 Conflict."""
    headers = {**staff_headers, "Idempotency-Key": "idem-entry-002"}
    first_payload = {
        "dni_nie": "87654321X",
        "venue_id": gym_setup["active_venue"].id,
    }
    second_payload = {
        "dni_nie": "11223344A",
        "venue_id": gym_setup["active_venue"].id,
    }

    first_resp = client.post("/entries/", json=first_payload, headers=headers)
    assert first_resp.status_code == 403

    conflict_resp = client.post("/entries/", json=second_payload, headers=headers)
    assert conflict_resp.status_code == 409
    assert AccessControl.objects.count() == 1


@pytest.mark.django_db
def test_entry_denied_without_employee_model(client, staff_user, gym_setup):
    """An authenticated user with Django permission alone is not an Employee."""
    token = _create_token(staff_user.pk)
    response = client.post(
        "/entries/",
        json={"dni_nie": "87654321X", "venue_id": gym_setup["active_venue"].id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert AccessControl.objects.count() == 0


@pytest.mark.django_db
def test_entry_denied_without_contract_model(client, staff_headers, gym_setup):
    """A missing Contract model must never grant access by default."""
    response = client.post(
        "/entries/",
        json={"dni_nie": "87654321X", "venue_id": gym_setup["active_venue"].id},
        headers=staff_headers,
    )
    assert response.status_code == 403
    assert response.json()["result"] == "denied"
    assert AccessControl.objects.count() == 1


@pytest.mark.django_db
def test_entry_same_key_with_normalized_dni_replays(client, staff_headers, gym_setup):
    """Equivalent DNI spellings represent the same request, not another entry."""
    headers = {**staff_headers, "Idempotency-Key": "idem-normalized"}
    venue_id = gym_setup["active_venue"].id
    first = client.post(
        "/entries/",
        json={"dni_nie": " 87654321x ", "venue_id": venue_id},
        headers=headers,
    )
    second = client.post(
        "/entries/",
        json={"dni_nie": "87654321X", "venue_id": venue_id},
        headers=headers,
    )
    assert first.status_code == second.status_code == 403
    assert first.json() == second.json()
    assert AccessControl.objects.count() == 1


@pytest.mark.django_db
def test_entry_distinct_keys_create_distinct_attempts(client, staff_headers, gym_setup):
    """New attempts must be logged separately, even for the same member."""
    payload = {"dni_nie": "87654321X", "venue_id": gym_setup["active_venue"].id}
    for key in ("attempt-one", "attempt-two"):
        response = client.post(
            "/entries/", json=payload, headers={**staff_headers, "Idempotency-Key": key}
        )
        assert response.status_code == 403
    assert AccessControl.objects.count() == 2


@pytest.mark.django_db
def test_entry_idempotency_is_persisted_in_database(client, staff_headers, gym_setup):
    """A retry must not rely on an ephemeral process-local cache."""
    headers = {**staff_headers, "Idempotency-Key": "durable-attempt"}
    payload = {"dni_nie": "87654321X", "venue_id": gym_setup["active_venue"].id}
    first = client.post("/entries/", json=payload, headers=headers)
    record = AccessControl.objects.get()
    assert record.idempotency_key == "durable-attempt"
    assert record.request_fingerprint
    second = client.post("/entries/", json=payload, headers=headers)
    assert second.json() == first.json()
    assert AccessControl.objects.count() == 1
