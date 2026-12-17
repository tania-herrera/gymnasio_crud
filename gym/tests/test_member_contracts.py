"""US-09 output contract, independent of the database."""

import json
from datetime import datetime
from decimal import Decimal

import pytest
from django.http import HttpRequest
from ninja import NinjaAPI
from pydantic import ValidationError

from api.schemas.member_contracts import MemberContractOut


@pytest.fixture
def contract():
    return {
        "id": 25,
        "plan": {
            "id": 2,
            "name": "Plan trimestral",
            "duration": 3,
            "price": Decimal("120.000"),
        },
        "start_date": datetime.fromisoformat("2026-12-10T10:30:00+01:00"),
        "end_date": datetime.fromisoformat("2027-03-10T10:30:00+01:00"),
        "current_status": "active",
        "payment": {
            "id": 18,
            "amount": Decimal("119.95"),
            "payment_date": datetime.fromisoformat("2026-12-09T09:00:00+01:00"),
        },
        "cancellation": None,
    }


@pytest.mark.parametrize("status", ["pending_start", "active", "expired"])
def test_contract_json(contract, status):
    contract["current_status"] = status
    result = MemberContractOut.model_validate(contract)
    assert isinstance(result.plan.price, Decimal)
    assert isinstance(result.payment.amount, Decimal)
    assert json.loads(result.model_dump_json()) == {
        "id": 25,
        "plan": {"id": 2, "name": "Plan trimestral", "duration": 3, "price": "120.000"},
        "formalization_date": "2026-12-09T09:00:00+01:00",
        "start_date": "2026-12-10T10:30:00+01:00",
        "end_date": "2027-03-10T10:30:00+01:00",
        "current_status": status,
        "payment": {
            "id": 18,
            "amount": "119.95",
            "payment_date": "2026-12-09T09:00:00+01:00",
        },
        "cancellation": None,
    }


def test_cancelled_contract(contract):
    contract["current_status"] = "cancelled"
    contract["cancellation"] = {
        "changed_at": "2026-12-11T12:15:00Z",
        "observation": "Cancelación solicitada por el socio.",
    }
    result = MemberContractOut.model_validate(contract).model_dump(mode="json")
    assert result["current_status"] == "cancelled"
    assert result["cancellation"] == contract["cancellation"]
    assert result["payment"]["id"] == 18


def test_missing_payment_is_represented_defensively(contract):
    contract["payment"] = None
    result = MemberContractOut.model_validate(contract).model_dump(mode="json")
    assert result["payment"] is None
    assert result["formalization_date"] is None


@pytest.mark.parametrize(
    "status", ["pending_payment", "unknown", "ACTIVE", "cancelled ", None]
)
def test_invalid_current_status(contract, status):
    contract["current_status"] = status
    with pytest.raises(ValidationError, match="current_status"):
        MemberContractOut.model_validate(contract)


def test_datetime_requires_timezone(contract):
    contract["start_date"] = datetime(2026, 12, 10)
    with pytest.raises(ValidationError, match="start_date"):
        MemberContractOut.model_validate(contract)


def test_cancelled_requires_event_details(contract):
    contract["current_status"] = "cancelled"
    with pytest.raises(ValidationError, match="cancellation"):
        MemberContractOut.model_validate(contract)


def test_output_schema_includes_formalization_date():
    schema = MemberContractOut.model_json_schema(mode="serialization")
    assert "formalization_date" in schema["required"]
    assert schema["properties"]["current_status"]["enum"] == [
        "pending_start",
        "active",
        "expired",
        "cancelled",
    ]


def test_ninja_response_serializes_payment_and_formalization(contract):
    item = MemberContractOut.model_validate(contract)
    response = NinjaAPI().create_response(HttpRequest(), item, status=200)
    body = json.loads(response.content)
    assert body["formalization_date"] == body["payment"]["payment_date"]
    assert body["formalization_date"] == "2026-12-09T09:00:00+01:00"
    assert body["payment"]["amount"] == "119.95"
    assert body["plan"]["price"] == "120.000"


@pytest.mark.parametrize("status", ["pending_start", "active", "expired"])
def test_non_cancelled_contract_rejects_cancellation(contract, status):
    contract["current_status"] = status
    contract["cancellation"] = {
        "changed_at": "2026-12-11T12:15:00Z",
        "observation": "Cancelación registrada",
    }
    with pytest.raises(ValidationError, match="cancellation"):
        MemberContractOut.model_validate(contract)


@pytest.mark.django_db
def test_contract_route_rejects_invalid_input_and_missing_member():
    from ninja import Router
    from ninja.testing import TestClient

    from api.models import Member
    from api.routers.member_contracts import register_member_contracts

    router = Router()
    # These responses must precede any access to contracts or history.
    register_member_contracts(router, Member, None, None)
    client = TestClient(router)
    for path in ("/0/contracts", "/1/contracts?limit=0", "/1/contracts?offset=-1"):
        response = client.get(path)
        assert response.status_code == 422
        assert isinstance(response.json()["detail"], list)

    response = client.get("/999999/contracts")
    assert response.status_code == 404
    assert response.json() == {"detail": "Member not found"}


@pytest.mark.django_db
def test_contract_route_checks_can_view_before_lookup():
    from ninja import Router
    from ninja.testing import TestClient

    from api.models import Member
    from api.routers.member_contracts import register_member_contracts

    router = Router()
    register_member_contracts(
        router,
        Member,
        None,
        None,
        can_view=lambda user, member_id: user == "operator",
    )
    client = TestClient(router)
    assert client.get("/999999/contracts", auth="denied").status_code == 403
    assert client.get("/999999/contracts", auth="operator").status_code == 404
