"""Unit and integration tests for US-02: InstalmentPlan CRUD (CT-02)."""

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import InstalmentPlan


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
        "name": "Quarterly One-Time",
        "duration": 3,
        "price": "120.00",
        "payment_frequency": "one_time",
    }
    response = api_client.post("/instalment-plans/", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["name"] == "Quarterly One-Time"
    assert data["duration"] == 3
    assert Decimal(data["price"]) == Decimal("120.00")
    assert data["payment_frequency"] == "one_time"
    assert data["status"] is True


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        {
            "name": "   ",
            "duration": 1,
            "price": "30.00",
            "payment_frequency": "monthly",
        },
        {
            "name": "Zero Duration",
            "duration": 0,
            "price": "30.00",
            "payment_frequency": "monthly",
        },
        {
            "name": "Negative Price",
            "duration": 1,
            "price": "-10.00",
            "payment_frequency": "monthly",
        },
        {
            "name": "Invalid Frequency",
            "duration": 1,
            "price": "30.00",
            "payment_frequency": "weekly",
        },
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
        payment_frequency="one_time",
    )
    payload = {
        "name": "annual vip",
        "duration": 12,
        "price": "40.00",
        "payment_frequency": "monthly",
    }
    response = api_client.post("/instalment-plans/", json=payload, headers=auth_headers)
    assert response.status_code == 409


@pytest.mark.django_db
def test_list_and_filter_instalment_plans_by_status(api_client, auth_headers):
    """Listing supports returning all plans or filtering by status=true|false."""
    InstalmentPlan.objects.create(
        name="Monthly Active",
        duration=1,
        price=Decimal("39.90"),
        payment_frequency="monthly",
        status=True,
    )
    InstalmentPlan.objects.create(
        name="Monthly Legacy",
        duration=1,
        price=Decimal("29.90"),
        payment_frequency="monthly",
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
        payment_frequency="monthly",
    )
    ok_resp = api_client.get(f"/instalment-plans/{plan.id}", headers=auth_headers)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["name"] == "Monthly Basic"

    not_found = api_client.get("/instalment-plans/999999", headers=auth_headers)
    assert not_found.status_code == 404


@pytest.mark.django_db
def test_update_instalment_plan_without_contracts(api_client, auth_headers):
    """Plans without associated contracts allow modifying all fields."""
    plan = InstalmentPlan.objects.create(
        name="Quarterly Base",
        duration=3,
        price=Decimal("99.00"),
        payment_frequency="one_time",
    )
    response = api_client.patch(
        f"/instalment-plans/{plan.id}",
        json={"name": "Quarterly Plus", "price": "105.50"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Quarterly Plus"
    assert Decimal(data["price"]) == Decimal("105.50")


@pytest.mark.django_db
def test_update_instalment_plan_with_contracts_protects_commercial_terms(
    api_client, auth_headers
):
    """Plans with existing contracts reject commercial changes (409) but allow name/status."""
    plan = InstalmentPlan.objects.create(
        name="Annual Legacy",
        duration=12,
        price=Decimal("360.00"),
        payment_frequency="one_time",
    )
    with patch.object(InstalmentPlan, "has_contracts", return_value=True):
        conflict = api_client.patch(
            f"/instalment-plans/{plan.id}",
            json={"price": "400.00"},
            headers=auth_headers,
        )
        assert conflict.status_code == 409

        ok_update = api_client.patch(
            f"/instalment-plans/{plan.id}",
            json={"name": "Annual Legacy (Retired)", "status": False},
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
        payment_frequency="monthly",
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
def test_delete_instalment_plan_with_and_without_contracts(api_client, auth_headers):
    """Deletes physically (204) when unused; blocks deletion (409) when referenced."""
    plan_in_use = InstalmentPlan.objects.create(
        name="Plan In Use",
        duration=1,
        price=Decimal("30.00"),
        payment_frequency="monthly",
    )
    with patch.object(InstalmentPlan, "has_contracts", return_value=True):
        resp_conflict = api_client.delete(
            f"/instalment-plans/{plan_in_use.id}", headers=auth_headers
        )
        assert resp_conflict.status_code == 409

    plan_unused = InstalmentPlan.objects.create(
        name="Plan Unused",
        duration=1,
        price=Decimal("30.00"),
        payment_frequency="monthly",
    )
    resp_delete = api_client.delete(
        f"/instalment-plans/{plan_unused.id}", headers=auth_headers
    )
    assert resp_delete.status_code == 204
    assert not InstalmentPlan.objects.filter(id=plan_unused.id).exists()
