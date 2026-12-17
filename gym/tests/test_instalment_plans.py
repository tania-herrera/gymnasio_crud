"""Unit and integration tests for US-02: InstalmentPlan CRUD (CT-02)."""

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import IntegrityError
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import InstalmentPlan
from api.models.instalment_plan import ContractCheckUnavailableError


@pytest.fixture(autouse=True)
def clear_cache():
    """Ensure cache is clean before and after each test."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def auth_headers(db):
    """Create an authenticated user and return Bearer JWT headers."""
    user = User.objects.create_user(
        username="admin_test",
        email="admin@gym.test",
        password="TestPassword123",
    )
    token = _create_token(user.pk)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api_client():
    """Return a Ninja TestClient bound to the main API router."""
    return TestClient(api)


@pytest.mark.django_db
def test_instalment_plans_require_authentication(api_client):
    """Requests without a Bearer JWT header must return 401."""
    response = api_client.get("/instalment-plans/")
    assert response.status_code == 401


@pytest.mark.django_db
def test_create_valid_instalment_plan(api_client, auth_headers):
    """Creating a valid plan returns 201 and sets status=True by default."""
    payload = {
        "name": "Quarterly Plan",
        "duration": 3,
        "price": "120.00",
    }
    response = api_client.post("/instalment-plans/", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["name"] == "Quarterly Plan"
    assert data["duration"] == 3
    assert Decimal(data["price"]) == Decimal("120.00")
    assert data["status"] is True
    assert "payment_frequency" not in data


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   ", "duration": 1, "price": "30.00"},
        {"name": "Zero Duration", "duration": 0, "price": "30.00"},
        {"name": "Negative Price", "duration": 1, "price": "-10.00"},
        {"name": "Zero Price", "duration": 1, "price": "0.00"},
    ],
)
def test_create_invalid_instalment_plan_returns_422(api_client, auth_headers, payload):
    """Invalid input payloads must be rejected with 422 Unprocessable Entity."""
    response = api_client.post("/instalment-plans/", json=payload, headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.django_db
def test_create_duplicate_name_returns_409(api_client, auth_headers):
    """Duplicate plan names (case-insensitive) must return 409 Conflict."""
    InstalmentPlan.objects.create(
        name="Annual VIP",
        duration=12,
        price=Decimal("450.00"),
    )
    payload = {
        "name": "annual vip",
        "duration": 12,
        "price": "400.00",
    }
    response = api_client.post("/instalment-plans/", json=payload, headers=auth_headers)
    assert response.status_code == 409


@pytest.mark.django_db
def test_create_idempotency_same_key_same_payload_returns_original(
    api_client, auth_headers
):
    """Repeating POST with the same Idempotency-Key and payload returns 201 without duplicating."""
    headers = {**auth_headers, "Idempotency-Key": "idem-plan-001"}
    payload = {"name": "Monthly Standard", "duration": 1, "price": "39.90"}

    first_resp = api_client.post("/instalment-plans/", json=payload, headers=headers)
    assert first_resp.status_code == 201
    first_data = first_resp.json()

    second_resp = api_client.post("/instalment-plans/", json=payload, headers=headers)
    assert second_resp.status_code == 201
    assert second_resp.json() == first_data
    assert InstalmentPlan.objects.filter(name="Monthly Standard").count() == 1


@pytest.mark.django_db
def test_create_idempotency_same_key_different_payload_returns_409(
    api_client, auth_headers
):
    """Reusing an Idempotency-Key with different payload data must return 409 Conflict."""
    headers = {**auth_headers, "Idempotency-Key": "idem-plan-002"}
    first_payload = {"name": "Monthly Basic", "duration": 1, "price": "29.90"}
    second_payload = {"name": "Monthly Basic", "duration": 1, "price": "35.00"}

    first_resp = api_client.post(
        "/instalment-plans/", json=first_payload, headers=headers
    )
    assert first_resp.status_code == 201

    conflict_resp = api_client.post(
        "/instalment-plans/", json=second_payload, headers=headers
    )
    assert conflict_resp.status_code == 409
    assert InstalmentPlan.objects.count() == 1


@pytest.mark.django_db
def test_list_and_filter_instalment_plans_by_status(api_client, auth_headers):
    """Listing supports returning all plans or filtering by status=true|false."""
    InstalmentPlan.objects.create(
        name="Monthly Active",
        duration=1,
        price=Decimal("39.90"),
        status=True,
    )
    InstalmentPlan.objects.create(
        name="Monthly Legacy",
        duration=1,
        price=Decimal("29.90"),
        status=False,
    )

    resp_all = api_client.get("/instalment-plans/", headers=auth_headers)
    assert resp_all.status_code == 200
    assert len(resp_all.json()) == 2

    resp_active = api_client.get("/instalment-plans/?status=true", headers=auth_headers)
    assert resp_active.status_code == 200
    assert [p["name"] for p in resp_active.json()] == ["Monthly Active"]

    resp_inactive = api_client.get(
        "/instalment-plans/?status=false", headers=auth_headers
    )
    assert resp_inactive.status_code == 200
    assert [p["name"] for p in resp_inactive.json()] == ["Monthly Legacy"]


@pytest.mark.django_db
def test_retrieve_existing_and_missing_instalment_plan(api_client, auth_headers):
    """Retrieving an existing ID returns 200; a non-existent ID returns 404."""
    plan = InstalmentPlan.objects.create(
        name="Monthly Basic",
        duration=1,
        price=Decimal("35.00"),
    )
    ok_resp = api_client.get(f"/instalment-plans/{plan.id}", headers=auth_headers)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["name"] == "Monthly Basic"

    not_found = api_client.get("/instalment-plans/999999", headers=auth_headers)
    assert not_found.status_code == 404


@pytest.mark.django_db
def test_has_contracts_raises_when_contract_model_unavailable():
    """has_contracts() must not default to False when Contract model is not registered."""
    plan = InstalmentPlan.objects.create(
        name="Unchecked Plan",
        duration=1,
        price=Decimal("30.00"),
    )
    with patch(
        "api.models.instalment_plan.apps.get_model",
        side_effect=LookupError("Contract model unavailable"),
    ):
        with pytest.raises(ContractCheckUnavailableError):
            plan.has_contracts()


@pytest.mark.django_db
def test_update_instalment_plan_without_contracts_and_omitted_fields(
    api_client, auth_headers
):
    """Plans without contracts allow updating commercial fields; omitted fields keep values."""
    plan = InstalmentPlan.objects.create(
        name="Quarterly Base",
        duration=3,
        price=Decimal("99.00"),
    )
    with patch.object(InstalmentPlan, "has_contracts", return_value=False):
        response = api_client.patch(
            f"/instalment-plans/{plan.id}",
            json={"price": "105.50"},
            headers=auth_headers,
        )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Quarterly Base"
    assert data["duration"] == 3
    assert Decimal(data["price"]) == Decimal("105.50")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        {"name": None},
        {"duration": None},
        {"price": None},
        {"status": None},
    ],
)
def test_update_instalment_plan_explicit_null_returns_422(
    api_client, auth_headers, payload
):
    """Sending explicit null for non-nullable fields in PATCH must return 422."""
    plan = InstalmentPlan.objects.create(
        name="Strict Plan",
        duration=1,
        price=Decimal("30.00"),
    )
    response = api_client.patch(
        f"/instalment-plans/{plan.id}",
        json=payload,
        headers=auth_headers,
    )
    assert response.status_code == 422


@pytest.mark.django_db
def test_update_instalment_plan_duplicate_name_returns_409(api_client, auth_headers):
    """Renaming a plan to an existing name returns 409 Conflict."""
    InstalmentPlan.objects.create(
        name="Existing Plan",
        duration=1,
        price=Decimal("30.00"),
    )
    plan = InstalmentPlan.objects.create(
        name="Another Plan",
        duration=3,
        price=Decimal("80.00"),
    )
    with patch.object(InstalmentPlan, "has_contracts", return_value=False):
        response = api_client.patch(
            f"/instalment-plans/{plan.id}",
            json={"name": "existing plan"},
            headers=auth_headers,
        )
    assert response.status_code == 409


@pytest.mark.django_db
def test_non_duplicate_integrity_error_is_not_masked_as_409(api_client, auth_headers):
    """IntegrityErrors unrelated to duplicate name must not return a duplicate-name 409."""
    with patch.object(
        InstalmentPlan.objects,
        "create",
        side_effect=IntegrityError("CHECK constraint failed: duration > 0"),
    ):
        with pytest.raises(IntegrityError):
            api_client.post(
                "/instalment-plans/",
                json={"name": "Valid Name", "duration": 1, "price": "25.00"},
                headers=auth_headers,
            )


@pytest.mark.django_db
def test_update_instalment_plan_with_contracts_protects_commercial_terms(
    api_client, auth_headers
):
    """Plans with existing contracts reject name/duration/price changes (409) but allow status."""
    plan = InstalmentPlan.objects.create(
        name="Annual Legacy",
        duration=12,
        price=Decimal("360.00"),
    )
    with patch.object(InstalmentPlan, "has_contracts", return_value=True):
        for protected_payload in [
            {"name": "Annual Legacy Renamed"},
            {"duration": 6},
            {"price": "400.00"},
        ]:
            conflict = api_client.patch(
                f"/instalment-plans/{plan.id}",
                json=protected_payload,
                headers=auth_headers,
            )
            assert conflict.status_code == 409

        ok_update = api_client.patch(
            f"/instalment-plans/{plan.id}",
            json={"status": False},
            headers=auth_headers,
        )
        assert ok_update.status_code == 200
        assert ok_update.json()["status"] is False


@pytest.mark.django_db
def test_toggle_instalment_plan_status_is_idempotent(api_client, auth_headers):
    """Disabling the same instalment plan twice is idempotent and returns 200."""
    plan = InstalmentPlan.objects.create(
        name="Monthly Flexible",
        duration=1,
        price=Decimal("42.00"),
        status=True,
    )
    for _ in range(2):
        resp = api_client.patch(
            f"/instalment-plans/{plan.id}/status",
            json={"status": False},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] is False


@pytest.mark.django_db
def test_delete_endpoint_is_not_exposed(api_client, auth_headers):
    """Physical deletion endpoint DELETE /instalment-plans/{id} must not exist (405)."""
    plan = InstalmentPlan.objects.create(
        name="Permanent Plan",
        duration=1,
        price=Decimal("30.00"),
    )
    resp = api_client.delete(f"/instalment-plans/{plan.id}", headers=auth_headers)
    assert resp.status_code == 405
    assert InstalmentPlan.objects.filter(id=plan.id).exists()
