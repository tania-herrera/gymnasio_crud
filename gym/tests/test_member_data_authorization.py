"""Authorization and object-ownership tests for US-07, US-09, and US-10 endpoints."""

import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from api.auth import _create_token
from api.models import (
    Company,
    Contract,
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


def _create_member_with_offset(
    *,
    username: str,
    dni: str,
    venue: Venue,
    plan: InstalmentPlan,
    socios_group: Group,
    amount: str | None = None,
    id_padding_users: int = 0,
    id_padding_persons: int = 0,
) -> dict:
    for i in range(id_padding_users):
        User.objects.create_user(username=f"pad_u_{username}_{i}", password="pw")
    user = User.objects.create_user(username=username, password="pw")
    user.groups.add(socios_group)

    for i in range(id_padding_persons):
        Person.objects.create(
            dni_nie=f"PAD{username[-2:]}{i:04d}Z",
            first_name="Pad",
            last_name="Person",
            date_of_birth=date(1990, 1, 1),
            email=f"pad_{username}_{i}@example.com",
        )
    person = Person.objects.create(
        user=user,
        dni_nie=dni,
        first_name=f"Name_{username}",
        last_name="Member",
        date_of_birth=date(1992, 5, 10),
        email=f"{username}@example.com",
    )
    member = Member.objects.create(person=person, venue=venue, status=True)

    contract = None
    payment = None
    if amount is not None:
        contract = formalize_contract(
            member_id=member.id,
            instalment_plan_id=plan.id,
            venue_id=venue.id,
            start_date=timezone.now(),
            amount=Decimal(amount),
        )
        payment = contract.payment
    return {
        "user": user,
        "person": person,
        "member": member,
        "contract": contract,
        "payment": payment,
    }


@pytest.fixture
def authz_world(db):
    """Create isolated members (with divergent PKs), roles, contracts, and payments."""
    call_command("load_initial_groups")
    socios_group = Group.objects.get(name="Socios")
    empleados_group = Group.objects.get(name="Empleados")
    admin_group = Group.objects.get(name="Administrador")

    company = Company.objects.create(
        name="Gym Authz S.L.",
        tax_id="B12345674",
        address="Calle Seguridad 1",
        city="Madrid",
        province="M",
        zip_code="28001",
        phone="+34910000001",
        email="authz@gym.test",
        website="https://gym.test",
        currency="EUR",
        status=True,
    )
    venue = Venue.objects.create(
        company=company,
        name="Sede Authz",
        address="Calle Seguridad 2",
        city="Madrid",
        province="M",
        zip_code="28001",
        phone="+34910000002",
        email="sede@gym.test",
        status=True,
    )
    plan = InstalmentPlan.objects.create(
        name="Plan Authz Mensual",
        duration=1,
        price=Decimal("45.00"),
        status=True,
    )
    plan_b = InstalmentPlan.objects.create(
        name="Plan Authz Trimestral",
        duration=3,
        price=Decimal("90.00"),
        status=True,
    )

    # Socio A and Socio B with intentionally divergent User.id, Person.id, Member.id
    socio_a = _create_member_with_offset(
        username="socio_a",
        dni="11111111H",
        venue=venue,
        plan=plan,
        socios_group=socios_group,
        amount="45.00",
        id_padding_users=3,
        id_padding_persons=2,
    )
    socio_b = _create_member_with_offset(
        username="socio_b",
        dni="22222222J",
        venue=venue,
        plan=plan_b,
        socios_group=socios_group,
        amount="90.00",
        id_padding_users=1,
        id_padding_persons=4,
    )
    socio_empty = _create_member_with_offset(
        username="socio_empty",
        dni="33333333P",
        venue=venue,
        plan=plan,
        socios_group=socios_group,
        amount=None,
    )

    assert (
        len(
            {
                socio_a["user"].id,
                socio_a["person"].id,
                socio_a["member"].id,
            }
        )
        == 3
    )

    plain_user = User.objects.create_user(username="plain_registered", password="pw")

    staff_only = User.objects.create_user(
        username="staff_only_no_perms", password="pw", is_staff=True
    )

    empleado = User.objects.create_user(username="empleado_user", password="pw")
    empleado.groups.add(empleados_group)

    empleado_no_pay_perm = User.objects.create_user(
        username="empleado_missing_perm", password="pw"
    )
    # Emulates a user holding an unrelated role/perm or partial custom permission set
    view_member_perm = Permission.objects.get(
        content_type__app_label="api", codename="view_member"
    )
    empleado_no_pay_perm.user_permissions.add(view_member_perm)

    admin_user = User.objects.create_user(username="admin_user", password="pw")
    admin_user.groups.add(admin_group)

    superuser = User.objects.create_superuser(
        username="super_user", email="super@gym.test", password="pw"
    )

    inactive_operator = User.objects.create_user(
        username="inactive_op", password="pw", is_active=False
    )
    inactive_operator.groups.add(empleados_group)

    # Multi-group user: linked as Socio A AND belongs to Empleados
    multi_group_user = socio_a["user"]

    return {
        "socios_group": socios_group,
        "empleados_group": empleados_group,
        "socio_a": socio_a,
        "socio_b": socio_b,
        "socio_empty": socio_empty,
        "plain_user": plain_user,
        "staff_only": staff_only,
        "empleado": empleado,
        "empleado_no_pay_perm": empleado_no_pay_perm,
        "admin_user": admin_user,
        "superuser": superuser,
        "inactive_operator": inactive_operator,
        "multi_group_user": multi_group_user,
    }


@pytest.mark.django_db
def test_socio_can_read_own_contracts_detail_payments_and_csv(client, authz_world):
    """Socio A accesses own US-09, US-07 detail, US-10 JSON, and US-10 CSV."""
    sa = authz_world["socio_a"]
    sb = authz_world["socio_b"]
    headers = _auth_header_for(sa["user"])

    with CaptureQueriesContext(connection) as ctx:
        r_contracts = client.get(
            f"/members/{sa['member'].id}/contracts", headers=headers
        )
        r_detail = client.get(f"/contracts/{sa['contract'].id}", headers=headers)
        r_payments = client.get(f"/members/{sa['member'].id}/payments", headers=headers)
        r_csv = client.get(f"/members/{sa['member'].id}/payments.csv", headers=headers)
    _assert_no_db_writes(ctx.captured_queries)

    assert r_contracts.status_code == 200
    c_body = r_contracts.json()
    assert c_body["count"] == 1
    assert [item["id"] for item in c_body["items"]] == [sa["contract"].id]
    assert sb["contract"].id not in {item["id"] for item in c_body["items"]}

    assert r_detail.status_code == 200
    assert r_detail.json()["id"] == sa["contract"].id
    assert r_detail.json()["member_id"] == sa["member"].id

    assert r_payments.status_code == 200
    p_body = r_payments.json()
    assert p_body["count"] == 1
    assert [item["payment_id"] for item in p_body["items"]] == [sa["payment"].id]
    assert p_body["items"][0]["amount"] == "45.00"

    assert r_csv.status_code == 200
    csv_rows = list(csv.reader(io.StringIO(r_csv.content.decode("utf-8"))))
    assert csv_rows[0] == ["payment_id", "contract_id", "amount", "payment_date"]
    assert len(csv_rows) == 2
    assert csv_rows[1][0] == str(sa["payment"].id)
    assert csv_rows[1][1] == str(sa["contract"].id)
    assert csv_rows[1][2] == "45.00"


@pytest.mark.django_db
def test_socio_cannot_access_other_socio_contracts_payments_csv_or_detail(
    client, authz_world
):
    """Socio A gets 403 on Socio B's resources with zero DB writes and zero data leaks."""
    sa = authz_world["socio_a"]
    sb = authz_world["socio_b"]
    headers = _auth_header_for(sa["user"])

    endpoints = [
        f"/members/{sb['member'].id}/contracts",
        f"/members/{sb['member'].id}/payments",
        f"/members/{sb['member'].id}/payments.csv",
        f"/contracts/{sb['contract'].id}",
    ]

    with CaptureQueriesContext(connection) as ctx:
        responses = [client.get(url, headers=headers) for url in endpoints]
    _assert_no_db_writes(ctx.captured_queries)

    for resp in responses:
        assert resp.status_code == 403
        assert resp.json() == {"detail": "Forbidden"}
        raw = resp.content.decode("utf-8")
        assert sb["person"].dni_nie not in raw
        assert sb["person"].first_name not in raw
        assert "90.00" not in raw
        assert str(sb["contract"].id) not in raw
        assert str(sb["payment"].id) not in raw


@pytest.mark.django_db
def test_divergent_ids_do_not_grant_idor_access(client, authz_world):
    """Using User.id or Person.id as member_id never resolves ownership incorrectly."""
    sa = authz_world["socio_a"]
    sb = authz_world["socio_b"]
    headers = _auth_header_for(sa["user"])

    # Force Socio B's member_id or a distinct non-owned id != sa['member'].id
    bogus_ids = {sa["user"].id, sa["person"].id, sb["member"].id} - {sa["member"].id}
    assert bogus_ids
    for candidate_id in bogus_ids:
        for suffix in ("contracts", "payments", "payments.csv"):
            resp = client.get(f"/members/{candidate_id}/{suffix}", headers=headers)
            assert resp.status_code == 403


@pytest.mark.django_db
def test_unauthenticated_and_invalid_token_return_401(client, authz_world):
    """Missing or malformed Bearer token receives 401 across all 4 endpoints."""
    sa = authz_world["socio_a"]
    urls = [
        f"/members/{sa['member'].id}/contracts",
        f"/members/{sa['member'].id}/payments",
        f"/members/{sa['member'].id}/payments.csv",
        f"/contracts/{sa['contract'].id}",
    ]
    for url in urls:
        assert client.get(url).status_code == 401
        assert (
            client.get(
                url, headers={"Authorization": "Bearer invalid.jwt.token"}
            ).status_code
            == 401
        )


@pytest.mark.django_db
def test_inactive_operator_receives_401(client, authz_world):
    """Inactive user receives 401 even when holding Empleados permissions."""
    sa = authz_world["socio_a"]
    headers = _auth_header_for(authz_world["inactive_operator"])
    for url in (
        f"/members/{sa['member'].id}/contracts",
        f"/members/{sa['member'].id}/payments",
        f"/members/{sa['member'].id}/payments.csv",
        f"/contracts/{sa['contract'].id}",
    ):
        assert client.get(url, headers=headers).status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize(
    "actor_key",
    ["plain_user", "staff_only", "empleado_no_pay_perm"],
)
def test_unprivileged_staff_and_partial_perm_users_get_403(
    client, authz_world, actor_key
):
    """Plain registered users, is_staff alone, and insufficient perms receive 403."""
    sa = authz_world["socio_a"]
    headers = _auth_header_for(authz_world[actor_key])
    for url in (
        f"/members/{sa['member'].id}/contracts",
        f"/members/{sa['member'].id}/payments",
        f"/members/{sa['member'].id}/payments.csv",
        f"/contracts/{sa['contract'].id}",
    ):
        assert client.get(url, headers=headers).status_code == 403


@pytest.mark.django_db
def test_socio_group_without_view_contract_or_view_payment_gets_403_even_on_self(
    client, authz_world
):
    """Removing specific model view perms denies even own resource access (3-layer authz)."""
    sa = authz_world["socio_a"]
    limited_group = Group.objects.create(name="SociosLimitados")
    sa["user"].groups.set([limited_group])
    headers = _auth_header_for(sa["user"])

    assert (
        client.get(f"/members/{sa['member'].id}/contracts", headers=headers).status_code
        == 403
    )
    assert (
        client.get(f"/contracts/{sa['contract'].id}", headers=headers).status_code
        == 403
    )
    assert (
        client.get(f"/members/{sa['member'].id}/payments", headers=headers).status_code
        == 403
    )
    assert (
        client.get(
            f"/members/{sa['member'].id}/payments.csv", headers=headers
        ).status_code
        == 403
    )


@pytest.mark.django_db
def test_operator_without_payment_perm_cannot_read_or_export_payments(
    client, authz_world
):
    """Empleados user stripped of api.view_payment cannot access US-10 JSON or CSV."""
    sa = authz_world["socio_a"]
    op_contract_only = User.objects.create_user(
        username="op_contract_only", password="pw"
    )
    empleados = authz_world["empleados_group"]
    view_payment = Permission.objects.get(
        content_type__app_label="api", codename="view_payment"
    )
    empleados.permissions.remove(view_payment)
    try:
        op_contract_only.groups.add(empleados)
        headers = _auth_header_for(op_contract_only)
        assert (
            client.get(
                f"/members/{sa['member'].id}/contracts", headers=headers
            ).status_code
            == 200
        )
        assert (
            client.get(
                f"/members/{sa['member'].id}/payments", headers=headers
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/members/{sa['member'].id}/payments.csv", headers=headers
            ).status_code
            == 403
        )
    finally:
        empleados.permissions.add(view_payment)


@pytest.mark.django_db
@pytest.mark.parametrize("actor_key", ["empleado", "admin_user", "superuser"])
def test_authorized_staff_admin_and_superuser_access_any_member(
    client, authz_world, actor_key
):
    """Empleados, Administrador, and active superusers read both A and B + JSON/CSV match."""
    sb = authz_world["socio_b"]
    headers = _auth_header_for(authz_world[actor_key])

    r_c = client.get(f"/members/{sb['member'].id}/contracts", headers=headers)
    r_d = client.get(f"/contracts/{sb['contract'].id}", headers=headers)
    r_p = client.get(f"/members/{sb['member'].id}/payments", headers=headers)
    r_csv = client.get(f"/members/{sb['member'].id}/payments.csv", headers=headers)

    assert r_c.status_code == 200 and r_c.json()["count"] == 1
    assert r_d.status_code == 200 and r_d.json()["id"] == sb["contract"].id
    assert r_p.status_code == 200 and r_p.json()["count"] == 1

    p_item = r_p.json()["items"][0]
    assert r_csv.status_code == 200
    csv_rows = list(csv.reader(io.StringIO(r_csv.content.decode("utf-8"))))
    assert len(csv_rows) == 2
    assert csv_rows[1] == [
        str(p_item["payment_id"]),
        str(p_item["contract_id"]),
        p_item["amount"],
        p_item["payment_date"],
    ]


@pytest.mark.django_db
def test_multi_group_user_socios_and_empleados_can_read_other_member(
    client, authz_world
):
    """User belonging to both Socios and Empleados gains operator access to Socio B."""
    sa = authz_world["socio_a"]
    sb = authz_world["socio_b"]
    sa["user"].groups.add(authz_world["empleados_group"])
    headers = _auth_header_for(sa["user"])

    assert (
        client.get(f"/members/{sb['member'].id}/contracts", headers=headers).status_code
        == 200
    )
    assert (
        client.get(f"/contracts/{sb['contract'].id}", headers=headers).status_code
        == 200
    )
    assert (
        client.get(f"/members/{sb['member'].id}/payments", headers=headers).status_code
        == 200
    )
    assert (
        client.get(
            f"/members/{sb['member'].id}/payments.csv", headers=headers
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_nonexistent_resources_return_403_for_socio_and_404_for_operator(
    client, authz_world
):
    """Never leak existence of arbitrary member_id/contract_id to unauthorized users."""
    socio_headers = _auth_header_for(authz_world["socio_a"]["user"])
    plain_headers = _auth_header_for(authz_world["plain_user"])
    op_headers = _auth_header_for(authz_world["empleado"])
    admin_headers = _auth_header_for(authz_world["admin_user"])

    missing_urls = [
        "/members/999999/contracts",
        "/members/999999/payments",
        "/members/999999/payments.csv",
        "/contracts/999999",
    ]
    for url in missing_urls:
        assert client.get(url, headers=socio_headers).status_code == 403
        assert client.get(url, headers=plain_headers).status_code == 403
        assert client.get(url, headers=op_headers).status_code == 404
        assert client.get(url, headers=admin_headers).status_code == 404


@pytest.mark.django_db
def test_empty_member_returns_200_for_owner_and_operator_but_403_for_other_socio(
    client, authz_world
):
    """Member without contracts or payments returns 200 empty for self/staff, 403 for others."""
    empty = authz_world["socio_empty"]
    other = authz_world["socio_a"]

    for actor in (empty["user"], authz_world["empleado"]):
        headers = _auth_header_for(actor)
        r_c = client.get(f"/members/{empty['member'].id}/contracts", headers=headers)
        r_p = client.get(f"/members/{empty['member'].id}/payments", headers=headers)
        r_csv = client.get(
            f"/members/{empty['member'].id}/payments.csv", headers=headers
        )

        assert r_c.status_code == 200
        assert r_c.json() == {"items": [], "count": 0}
        assert r_p.status_code == 200
        assert r_p.json() == {"items": [], "count": 0}
        assert r_csv.status_code == 200
        rows = list(csv.reader(io.StringIO(r_csv.content.decode("utf-8"))))
        assert rows == [["payment_id", "contract_id", "amount", "payment_date"]]

    other_headers = _auth_header_for(other["user"])
    assert (
        client.get(
            f"/members/{empty['member'].id}/contracts", headers=other_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/members/{empty['member'].id}/payments", headers=other_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/members/{empty['member'].id}/payments.csv", headers=other_headers
        ).status_code
        == 403
    )


@pytest.mark.django_db
def test_get_endpoints_cause_no_db_side_effects_on_allowed_or_denied_requests(
    client, authz_world
):
    """Ensure read paths leave Contract, Payment, and ContractStatusHistory counts untouched."""
    sa = authz_world["socio_a"]
    sb = authz_world["socio_b"]

    before = (
        Contract.objects.count(),
        Payment.objects.count(),
        ContractStatusHistory.objects.count(),
    )
    for headers, target in (
        (_auth_header_for(sa["user"]), sa),
        (_auth_header_for(sa["user"]), sb),
        (_auth_header_for(authz_world["empleado"]), sb),
    ):
        for url in (
            f"/members/{target['member'].id}/contracts",
            f"/members/{target['member'].id}/payments",
            f"/members/{target['member'].id}/payments.csv",
            f"/contracts/{target['contract'].id}",
        ):
            with CaptureQueriesContext(connection) as ctx:
                client.get(url, headers=headers)
            _assert_no_db_writes(ctx.captured_queries)

    after = (
        Contract.objects.count(),
        Payment.objects.count(),
        ContractStatusHistory.objects.count(),
    )
    assert after == before
