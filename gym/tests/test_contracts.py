"""Contract API tests for US-07."""

from datetime import timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.utils import timezone

from api.auth import _create_token
from api.models.contract_status import ContractStatus
from api.models import (
    Contract,
    ContractIdempotency,
    ContractStatusHistory,
    InstalmentPlan,
    Payment,
)
from tests.test_contract_integrity import create_contract


pytestmark = pytest.mark.django_db

URL = "/contracts"
MADRID = ZoneInfo("Europe/Madrid")


def build_contract_request_body(contract):
    body = {
        "member_id": contract.member_id,
        "instalment_plan_id": contract.instalment_plan_id,
        "venue_id": contract.venue_id,
        "start_date": timezone.now().astimezone(MADRID).isoformat(),
        "payment": {"amount": "120.00"},
    }

    contract.delete()

    return body


@pytest.fixture
def request_body(db):
    return build_contract_request_body(create_contract())


def post_contract(client, auth_headers, body):
    return client.post(
        URL,
        json=body,
        headers=auth_headers,
    )


def assert_no_records():
    assert Contract.objects.count() == 0
    assert Payment.objects.count() == 0
    assert ContractStatusHistory.objects.count() == 0
    assert ContractIdempotency.objects.count() == 0


@pytest.mark.parametrize(
    ("days", "expected_status"),
    [
        (0, ContractStatus.ACTIVE),
        (1, ContractStatus.PENDING_START),
    ],
)
def test_create_contract(client, auth_headers, request_body, days, expected_status):
    request_body["start_date"] = (
        timezone.now().astimezone(MADRID) + timedelta(days=days)
    ).isoformat()

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 201

    body = response.json()

    assert body["member_id"] == request_body["member_id"]
    assert body["venue_id"] == request_body["venue_id"]
    assert body["plan"]["id"] == request_body["instalment_plan_id"]
    assert body["current_status"] == expected_status
    assert body["payment"]["amount"] == "120.00"
    assert body["formalization_date"] == body["payment"]["payment_date"]

    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2


def test_create_contract_requires_authentication(client, request_body):
    response = client.post(
        URL,
        json=request_body,
    )

    assert response.status_code == 401
    assert_no_records()


@pytest.mark.parametrize(
    "field",
    ["member_id", "instalment_plan_id", "venue_id"],
)
def test_missing_contract_reference(client, auth_headers, request_body, field):
    request_body[field] = 999999

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 404
    assert_no_records()


def test_unavailable_plan(client, auth_headers, request_body):
    InstalmentPlan.objects.filter(pk=request_body["instalment_plan_id"]).update(
        status=False
    )

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 409
    assert_no_records()


def test_overlapping_contract(client, auth_headers, request_body):
    first = post_contract(client, auth_headers, request_body)

    assert first.status_code == 201

    second = post_contract(client, auth_headers, request_body)

    assert second.status_code == 409
    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2


def test_past_start_date(client, auth_headers, request_body):
    request_body["start_date"] = (
        timezone.now().astimezone(MADRID) - timedelta(days=1)
    ).isoformat()

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 422
    assert_no_records()


@pytest.mark.parametrize(
    "amount",
    ["0.00", "-1.00", "100.00", "130.00", "120.001"],
)
def test_invalid_payment(client, auth_headers, request_body, amount):
    request_body["payment"]["amount"] = amount

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 422
    assert_no_records()


def test_server_managed_fields_cannot_be_overridden(client, auth_headers, request_body):
    request_body["current_status"] = "cancelled"
    request_body["end_date"] = "2099-01-01T00:00:00Z"
    request_body["payment"]["payment_date"] = "2000-01-01T00:00:00Z"

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 201

    body = response.json()

    assert body["current_status"] == ContractStatus.ACTIVE
    assert not body["end_date"].startswith("2099")
    assert not body["payment"]["payment_date"].startswith("2000")


@pytest.mark.parametrize(
    ("field", "expected_detail"),
    [
        ("member_id", "Member not found."),
        ("instalment_plan_id", "Plan not found."),
        ("venue_id", "Venue not found."),
    ],
)
def test_missing_reference_error_detail(
    client, auth_headers, request_body, field, expected_detail
):
    request_body[field] = 999999

    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 404
    assert response.json()["detail"] == expected_detail
    assert_no_records()


@pytest.mark.parametrize(
    "target",
    [
        "api.routers.contracts.formalize_contract",
        "api.routers.contracts.serialize_contract",
        "api.services.contract_service.register_payment",
    ],
)
def test_unexpected_error_is_safe_and_atomic(
    client, auth_headers, request_body, target
):
    with patch(
        target,
        side_effect=RuntimeError("Sensitive internal error"),
    ):
        response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "Sensitive internal error" not in str(response.json())
    assert_no_records()


# ---------------------------------------------------------------------------
# Retrieve contract
# ---------------------------------------------------------------------------


@pytest.fixture
def created_contract(client, auth_headers, request_body):
    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 201

    return response.json()


@pytest.fixture
def contract_viewer_headers(db):
    group, _ = Group.objects.get_or_create(name="Empleados")
    perm = Permission.objects.get(
        content_type__app_label="api", codename="view_contract"
    )
    group.permissions.add(perm)
    operator = User.objects.create_user(
        username="contract_viewer_op",
        email="cv@gym.test",
        password="Password123!",
    )
    operator.groups.add(group)
    return {"Authorization": f"Bearer {_create_token(operator.pk)}"}


def test_get_contract(client, contract_viewer_headers, created_contract):
    contract_id = created_contract["id"]

    response = client.get(
        f"{URL}/{contract_id}",
        headers=contract_viewer_headers,
    )

    assert response.status_code == 200
    assert response.json() == created_contract


def test_get_contract_requires_authentication(client, created_contract):
    response = client.get(f"{URL}/{created_contract['id']}")

    assert response.status_code == 401


def test_get_contract_not_found(client, contract_viewer_headers):
    response = client.get(
        f"{URL}/999999",
        headers=contract_viewer_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Contract not found."


@pytest.mark.parametrize("contract_id", ["abc", "0", "-1"])
def test_get_contract_invalid_identifier(client, contract_viewer_headers, contract_id):
    response = client.get(
        f"{URL}/{contract_id}",
        headers=contract_viewer_headers,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "status",
    [
        ContractStatus.PENDING_START,
        ContractStatus.ACTIVE,
        ContractStatus.EXPIRED,
        ContractStatus.CANCELLED,
    ],
)
def test_get_contract_uses_latest_history(
    client, contract_viewer_headers, created_contract, status
):
    contract_id = created_contract["id"]

    latest = (
        ContractStatusHistory.objects.filter(contract_id=contract_id)
        .order_by("-changed_at", "-pk")
        .first()
    )

    event = ContractStatusHistory.objects.create(
        contract_id=contract_id,
        status=status,
        changed_at=latest.changed_at + timedelta(seconds=1),
        observation=("Test cancellation" if status == ContractStatus.CANCELLED else ""),
    )

    response = client.get(
        f"{URL}/{contract_id}",
        headers=contract_viewer_headers,
    )

    assert response.status_code == 200

    body = response.json()

    assert body["current_status"] == status
    assert body["payment"] == created_contract["payment"]

    if status == ContractStatus.CANCELLED:
        assert body["cancellation"]["observation"] == event.observation
    else:
        assert body["cancellation"] is None


def test_get_contract_does_not_modify_records(
    client, contract_viewer_headers, created_contract
):
    contract_id = created_contract["id"]

    def snapshot():
        return (
            list(Contract.objects.order_by("pk").values()),
            list(Payment.objects.order_by("pk").values()),
            list(ContractStatusHistory.objects.order_by("pk").values()),
            list(ContractIdempotency.objects.order_by("pk").values()),
        )

    before = snapshot()

    first = client.get(
        f"{URL}/{contract_id}",
        headers=contract_viewer_headers,
    )

    second = client.get(
        f"{URL}/{contract_id}",
        headers=contract_viewer_headers,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert snapshot() == before


def test_get_contract_unexpected_error_is_safe(
    client, contract_viewer_headers, created_contract
):
    contract_id = created_contract["id"]

    with patch(
        "api.routers.contracts.serialize_contract",
        side_effect=RuntimeError("Sensitive internal error"),
    ):
        response = client.get(
            f"{URL}/{contract_id}",
            headers=contract_viewer_headers,
        )

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "Sensitive internal error" not in str(response.json())

    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2
