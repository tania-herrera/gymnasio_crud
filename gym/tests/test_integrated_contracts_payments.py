"""Integration tests for mounted US-09, US-10, and US-21 routes on live API."""

import csv
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from api.api import api
from api.auth import _create_token
from api.models import (
    Company,
    ContractStatusHistory,
    InstalmentPlan,
    Member,
    Payment,
    Person,
    Venue,
)
from api.services.contract_service import formalize_contract

WRITE_VERBS = {"INSERT", "UPDATE", "DELETE", "REPLACE"}


def _auth_header_for(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {_create_token(user.pk)}"}


def _assert_no_db_writes(queries) -> None:
    writes = [
        q["sql"]
        for q in queries
        if q["sql"].strip()
        and q["sql"].lstrip().split(None, 1)[0].upper() in WRITE_VERBS
    ]
    assert writes == []


@pytest.fixture
def staff_operator(db):
    """Active staff user without api.view_payment unless granted explicitly."""
    return User.objects.create_user(
        username="staff_operator",
        email="staff@gym.test",
        password="Password123!",
        is_staff=True,
    )


@pytest.fixture
def payment_viewer(db):
    """Active non-staff user granted only api.view_payment (without operator role)."""
    user = User.objects.create_user(
        username="payment_viewer",
        email="viewer@gym.test",
        password="Password123!",
    )
    perm = Permission.objects.get(
        content_type__app_label="api", codename="view_payment"
    )
    user.user_permissions.add(perm)
    return User.objects.get(pk=user.pk)


@pytest.fixture
def operator_viewer(db):
    """Active Empleados operator granted view_contract and view_payment."""
    group, _ = Group.objects.get_or_create(name="Empleados")
    for codename in ("view_contract", "view_payment"):
        perm = Permission.objects.get(content_type__app_label="api", codename=codename)
        group.permissions.add(perm)
    user = User.objects.create_user(
        username="operator_viewer",
        email="op_viewer@gym.test",
        password="Password123!",
    )
    user.groups.add(group)
    return User.objects.get(pk=user.pk)


@pytest.fixture
def gym_member_setup(db):
    """Create real Company, Venue, InstalmentPlan, Person, and Member records."""
    company = Company.objects.create(
        name="Gym Integrado SL",
        tax_id="B12345678",
        province="28",
    )
    venue = Venue.objects.create(
        company=company,
        name="Sede Central",
        province="28",
        status=True,
    )
    plan = InstalmentPlan.objects.create(
        name="Plan Mensual Integrado",
        duration=1,
        price=Decimal("49.90"),
        status=True,
    )
    member_account = User.objects.create_user(
        username="socio_integrado",
        email="socio@gym.test",
        password="Password123!",
    )
    person = Person.objects.create(
        user=member_account,
        dni_nie="12345678Z",
        first_name="Lucia",
        last_name="Gomez",
        date_of_birth="1994-03-15",
        email="socio@gym.test",
    )
    member = Member.objects.create(person=person, venue=venue, status=True)
    return {
        "company": company,
        "venue": venue,
        "plan": plan,
        "member_account": member_account,
        "person": person,
        "member": member,
    }


def _formalize_for(setup, start_date):
    return formalize_contract(
        member_id=setup["member"].id,
        instalment_plan_id=setup["plan"].id,
        venue_id=setup["venue"].id,
        start_date=start_date,
        amount=setup["plan"].price,
        now=start_date if start_date <= timezone.now() else timezone.now(),
    )


@pytest.mark.django_db
def test_int01_mounted_routes_and_no_route_collision(
    client, auth_headers, staff_operator, operator_viewer, gym_member_setup
):
    """INT-01: All four routes resolve on live api and do not shadow existing member routes."""
    member = gym_member_setup["member"]
    dni = gym_member_setup["person"].dni_nie
    contract = _formalize_for(gym_member_setup, timezone.now())

    assert client.get(f"/members/{member.id}", headers=auth_headers).status_code == 200
    assert client.get(f"/members/by-dni/{dni}", headers=auth_headers).status_code == 200
    op_headers = _auth_header_for(operator_viewer)
    assert (
        client.get(f"/members/{member.id}/contracts", headers=op_headers).status_code
        == 200
    )
    assert (
        client.get(f"/members/{member.id}/payments", headers=op_headers).status_code
        == 200
    )
    assert (
        client.get(f"/members/{member.id}/payments.csv", headers=op_headers).status_code
        == 200
    )
    cancel_resp = client.post(
        f"/contracts/{contract.id}/cancellations",
        json={"observation": "Baja solicitada"},
        headers=_auth_header_for(staff_operator),
    )
    assert cancel_resp.status_code == 201


def test_int02_openapi_schema_exposes_mounted_routes():
    """INT-02: OpenAPI reflects US-09, US-10 JSON/CSV, and US-21 routes and security."""
    paths = api.get_openapi_schema()["paths"]

    contracts_path = "/api/members/{member_id}/contracts"
    payments_path = "/api/members/{member_id}/payments"
    csv_path = "/api/members/{member_id}/payments.csv"
    cancel_path = "/api/contracts/{contract_id}/cancellations"

    assert contracts_path in paths and "get" in paths[contracts_path]
    assert payments_path in paths and "get" in paths[payments_path]
    assert csv_path in paths and "get" in paths[csv_path]
    assert cancel_path in paths and "post" in paths[cancel_path]

    for path, method in (
        (contracts_path, "get"),
        (payments_path, "get"),
        (csv_path, "get"),
        (cancel_path, "post"),
    ):
        assert paths[path][method].get("security") == [{"JWTAuth": []}]

    csv_responses = {str(k): v for k, v in paths[csv_path]["get"]["responses"].items()}
    assert "text/csv" in csv_responses["200"]["content"]
    assert sorted(str(k) for k in paths[cancel_path]["post"]["responses"].keys()) == [
        "200",
        "201",
        "401",
        "403",
        "404",
        "409",
        "422",
        "500",
    ]


@pytest.mark.django_db
def test_int03_us09_member_contracts_pagination_errors_and_readonly(
    client, operator_viewer, gym_member_setup
):
    """INT-03: US-09 returns contracts ordered ascending, capped at 10, with 0 writes."""
    member = gym_member_setup["member"]
    op_headers = _auth_header_for(operator_viewer)
    assert client.get(f"/members/{member.id}/contracts").status_code == 401
    assert (
        client.get("/members/999999/contracts", headers=op_headers).status_code == 404
    )

    base = timezone.now()
    for idx in range(12):
        _formalize_for(gym_member_setup, base + timedelta(days=idx * 40))

    with CaptureQueriesContext(connection) as ctx:
        page1 = client.get(
            f"/members/{member.id}/contracts?limit=30&offset=0", headers=op_headers
        )
        page2 = client.get(
            f"/members/{member.id}/contracts?limit=10&offset=10", headers=op_headers
        )

    _assert_no_db_writes(ctx.captured_queries)
    assert page1.status_code == 200
    assert page2.status_code == 200

    body1 = page1.json()
    body2 = page2.json()
    assert body1["count"] == 12
    assert len(body1["items"]) == 10
    assert body2["count"] == 12
    assert len(body2["items"]) == 2
    assert body1["items"][0]["current_status"] == "active"
    assert body1["items"][1]["current_status"] == "pending_start"
    ids = [item["id"] for item in body1["items"] + body2["items"]]
    assert ids == sorted(ids)


@pytest.mark.django_db
@pytest.mark.parametrize("suffix", ["", ".csv"])
def test_int04_us10_authorization_policy(
    client,
    user,
    staff_operator,
    payment_viewer,
    operator_viewer,
    gym_member_setup,
    suffix,
):
    """INT-04: US-10 JSON/CSV enforce operator role or object ownership + api.view_payment."""
    member = gym_member_setup["member"]
    path = f"/members/{member.id}/payments{suffix}"

    assert client.get(path).status_code == 401
    assert client.get(path, headers=_auth_header_for(user)).status_code == 403
    assert (
        client.get(
            path, headers=_auth_header_for(gym_member_setup["member_account"])
        ).status_code
        == 403
    )
    assert client.get(path, headers=_auth_header_for(staff_operator)).status_code == 403
    assert client.get(path, headers=_auth_header_for(payment_viewer)).status_code == 403

    inactive_super = User.objects.create_user(
        username=f"inactive_super_{suffix or 'json'}",
        email="inact_su@gym.test",
        password="Password123!",
        is_active=False,
        is_superuser=True,
    )
    assert client.get(path, headers=_auth_header_for(inactive_super)).status_code == 401

    inactive_perm = User.objects.create_user(
        username=f"inactive_perm_{suffix or 'json'}",
        email="inact_perm@gym.test",
        password="Password123!",
        is_active=False,
    )
    perm = Permission.objects.get(
        content_type__app_label="api", codename="view_payment"
    )
    inactive_perm.user_permissions.add(perm)
    assert client.get(path, headers=_auth_header_for(inactive_perm)).status_code == 401

    assert (
        client.get(path, headers=_auth_header_for(operator_viewer)).status_code == 200
    )

    active_super = User.objects.create_user(
        username=f"active_super_{suffix or 'json'}",
        email="act_su@gym.test",
        password="Password123!",
        is_superuser=True,
    )
    assert client.get(path, headers=_auth_header_for(active_super)).status_code == 200


@pytest.mark.django_db
def test_int05_us10_json_and_csv_parity_and_readonly(
    client, operator_viewer, gym_member_setup
):
    """INT-05: US-10 JSON pagination and CSV export return identical ordered data with 0 writes."""
    member = gym_member_setup["member"]
    headers = _auth_header_for(operator_viewer)
    base = timezone.now()
    for idx in range(12):
        _formalize_for(gym_member_setup, base + timedelta(days=idx * 40))

    with CaptureQueriesContext(connection) as ctx:
        page1 = client.get(
            f"/members/{member.id}/payments?limit=25&offset=0", headers=headers
        )
        page2 = client.get(
            f"/members/{member.id}/payments?limit=10&offset=10", headers=headers
        )
        csv_resp = client.get(f"/members/{member.id}/payments.csv", headers=headers)

    _assert_no_db_writes(ctx.captured_queries)
    assert page1.status_code == page2.status_code == csv_resp.status_code == 200
    assert csv_resp["Content-Type"] == "text/csv; charset=utf-8"

    json_items = page1.json()["items"] + page2.json()["items"]
    assert page1.json()["count"] == 12
    assert len(page1.json()["items"]) == 10
    assert len(json_items) == 12

    csv_rows = list(csv.reader(io.StringIO(csv_resp.content.decode("utf-8"))))
    assert csv_rows[0] == ["payment_id", "contract_id", "amount", "payment_date"]
    assert len(csv_rows[1:]) == 12

    expected_csv_rows = [
        [
            str(item["payment_id"]),
            str(item["contract_id"]),
            item["amount"],
            item["payment_date"],
        ]
        for item in json_items
    ]
    assert csv_rows[1:] == expected_csv_rows


@pytest.mark.django_db
def test_int06_us21_cancellation_auth_idempotency_and_conflicts(
    client, user, staff_operator, payment_viewer, gym_member_setup
):
    """INT-06: US-21 enforces is_admin_operator, idempotent retry, and 409 conflicts."""
    contract = _formalize_for(gym_member_setup, timezone.now())
    url = f"/contracts/{contract.id}/cancellations"
    staff_headers = _auth_header_for(staff_operator)

    assert client.post(url, json={"observation": "Mudanza"}).status_code == 401
    assert (
        client.post(
            url, json={"observation": "Mudanza"}, headers=_auth_header_for(user)
        ).status_code
        == 403
    )
    assert (
        client.post(
            url,
            json={"observation": "Mudanza"},
            headers=_auth_header_for(payment_viewer),
        ).status_code
        == 403
    )

    inactive_staff = User.objects.create_user(
        username="inactive_staff",
        email="inact_staff@gym.test",
        password="Password123!",
        is_active=False,
        is_staff=True,
    )
    assert (
        client.post(
            url,
            json={"observation": "Mudanza"},
            headers=_auth_header_for(inactive_staff),
        ).status_code
        == 401
    )

    assert (
        client.post(
            "/contracts/999999/cancellations",
            json={"observation": "Mudanza"},
            headers=staff_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(url, json={"observation": "   "}, headers=staff_headers).status_code
        == 422
    )

    first = client.post(url, json={"observation": "Mudanza"}, headers=staff_headers)
    assert first.status_code == 201
    assert first.json()["status"] == "cancelled"
    assert first.json()["observation"] == "Mudanza"

    retry = client.post(url, json={"observation": "  Mudanza  "}, headers=staff_headers)
    assert retry.status_code == 200
    assert retry.json() == first.json()

    conflict = client.post(
        url, json={"observation": "Otro motivo"}, headers=staff_headers
    )
    assert conflict.status_code == 409
    assert (
        ContractStatusHistory.objects.filter(
            contract=contract, status="cancelled"
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_int07_cross_story_preservation_after_cancellation(
    client, staff_operator, operator_viewer, gym_member_setup
):
    """INT-07: Cancelling preserves US-10 payment history and US-07 idempotent replay."""
    member = gym_member_setup["member"]
    staff_headers = _auth_header_for(staff_operator)
    viewer_headers = _auth_header_for(operator_viewer)

    payload = {
        "member_id": member.id,
        "instalment_plan_id": gym_member_setup["plan"].id,
        "venue_id": gym_member_setup["venue"].id,
        "start_date": timezone.now().isoformat(),
        "payment": {"amount": "49.90"},
    }
    idem_headers = {**staff_headers, "Idempotency-Key": "int07-cross-story-key"}

    created = client.post("/contracts", json=payload, headers=idem_headers)
    assert created.status_code == 201
    contract_id = created.json()["id"]
    assert created.json()["current_status"] == "active"

    cancelled = client.post(
        f"/contracts/{contract_id}/cancellations",
        json={"observation": "Baja voluntaria"},
        headers=staff_headers,
    )
    assert cancelled.status_code == 201

    us09 = client.get(f"/members/{member.id}/contracts", headers=viewer_headers)
    assert us09.status_code == 200
    item = us09.json()["items"][0]
    assert item["id"] == contract_id
    assert item["current_status"] == "cancelled"
    assert item["cancellation"]["observation"] == "Baja voluntaria"
    assert item["payment"]["amount"] == "49.90"

    us10_json = client.get(f"/members/{member.id}/payments", headers=viewer_headers)
    us10_csv = client.get(f"/members/{member.id}/payments.csv", headers=viewer_headers)
    assert us10_json.status_code == 200
    assert us10_json.json()["count"] == 1
    assert us10_json.json()["items"][0]["contract_id"] == contract_id
    csv_rows = list(csv.reader(io.StringIO(us10_csv.content.decode("utf-8"))))
    assert len(csv_rows) == 2
    assert Payment.objects.filter(contract_id=contract_id).count() == 1

    replayed = client.post("/contracts", json=payload, headers=idem_headers)
    assert replayed.status_code == 201
    assert replayed.json() == created.json()
    assert replayed.json()["current_status"] == "active"
