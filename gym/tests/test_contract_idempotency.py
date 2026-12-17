"""Idempotency policy and HTTP integration tests for US-07."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
import pytest

from api.auth import _create_token
from api.models.contract_status import ContractStatus
from api.models import (
    Contract,
    ContractIdempotency,
    ContractStatusHistory,
    InstalmentPlan,
    Payment,
)
from api.services.contract_service import (
    InvalidIdempotencyKeyError,
    compute_contract_request_fingerprint,
    hash_idempotency_key,
)
from tests.test_contract_integrity import create_contract
from tests.test_contracts import build_contract_request_body


pytestmark = pytest.mark.django_db

URL = "/contracts"
MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def request_body(db):
    return build_contract_request_body(create_contract())


@pytest.fixture
def idempotent_headers(auth_headers):
    return {
        **auth_headers,
        "Idempotency-Key": str(uuid4()),
    }


def post_contract(client, headers, body):
    return client.post(
        URL,
        json=body,
        headers=headers,
    )


def snapshot():
    return (
        list(Contract.objects.order_by("pk").values()),
        list(Payment.objects.order_by("pk").values()),
        list(ContractStatusHistory.objects.order_by("pk").values()),
        list(ContractIdempotency.objects.order_by("pk").values()),
    )


def shifted_body(body, *, days: int):
    updated = deepcopy(body)
    updated["start_date"] = (
        datetime.fromisoformat(updated["start_date"]) + timedelta(days=days)
    ).isoformat()
    return updated


# ---------------------------------------------------------------------------
# Key hashing and payload fingerprint policy (unit)
# ---------------------------------------------------------------------------


def test_hash_idempotency_key_returns_none_when_omitted():
    assert hash_idempotency_key(None) is None


def test_hash_idempotency_key_strips_edges_and_hashes_utf8_lowercase():
    expected = hashlib.sha256(b"Key-001").hexdigest()

    digest = hash_idempotency_key("  Key-001\t\n")

    assert digest == expected
    assert len(digest) == 64
    assert digest == digest.lower()


def test_hash_idempotency_key_preserves_case_accents_spaces_and_unicode_form():
    assert hash_idempotency_key("Key-001") != hash_idempotency_key("key-001")
    assert hash_idempotency_key("clave-a") != hash_idempotency_key("clave-á")
    assert hash_idempotency_key("key one") != hash_idempotency_key("key  one")
    assert hash_idempotency_key("\u00e9") != hash_idempotency_key("e\u0301")


@pytest.mark.parametrize("raw_key", ["", "   ", "\t\n"])
def test_hash_idempotency_key_rejects_blank(raw_key):
    with pytest.raises(InvalidIdempotencyKeyError):
        hash_idempotency_key(raw_key)


def test_hash_idempotency_key_enforces_255_char_limit_after_strip():
    max_key = "k" * 255
    assert hash_idempotency_key(f"  {max_key}  ") == hash_idempotency_key(max_key)

    with pytest.raises(InvalidIdempotencyKeyError):
        hash_idempotency_key("k" * 256)


def test_request_fingerprint_treats_equivalent_amounts_and_instants_as_equal():
    madrid_dt = datetime(2026, 12, 16, 12, 0, tzinfo=MADRID)
    utc_dt = datetime(2026, 12, 16, 11, 0, tzinfo=timezone.utc)

    fp_int = compute_contract_request_fingerprint(
        member_id=1,
        instalment_plan_id=2,
        venue_id=3,
        start_date=madrid_dt,
        amount=Decimal("120"),
    )
    fp_one_decimal = compute_contract_request_fingerprint(
        member_id=1,
        instalment_plan_id=2,
        venue_id=3,
        start_date=utc_dt,
        amount=Decimal("120.0"),
    )
    fp_two_decimals = compute_contract_request_fingerprint(
        member_id=1,
        instalment_plan_id=2,
        venue_id=3,
        start_date=utc_dt,
        amount=Decimal("120.00"),
    )

    assert fp_int == fp_one_decimal == fp_two_decimals
    assert len(fp_int) == 64


# ---------------------------------------------------------------------------
# HTTP integration tests
# ---------------------------------------------------------------------------


def test_same_key_same_payload_returns_original(
    client, idempotent_headers, request_body
):
    first = post_contract(client, idempotent_headers, request_body)

    second = post_contract(client, idempotent_headers, request_body)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json() == first.json()

    record = ContractIdempotency.objects.get()
    raw_key = idempotent_headers["Idempotency-Key"]
    assert record.idempotency_key_hash == hash_idempotency_key(raw_key)
    assert record.idempotency_key_hash != raw_key
    assert len(record.request_fingerprint) == 64
    assert record.contract_id == first.json()["id"]


def test_same_key_different_payload_returns_conflict(
    client, idempotent_headers, request_body
):
    first = post_contract(client, idempotent_headers, request_body)

    assert first.status_code == 201

    before = snapshot()

    changed = shifted_body(request_body, days=120)

    second = post_contract(client, idempotent_headers, changed)

    assert second.status_code == 409
    assert snapshot() == before


def test_equivalent_amounts_replay_original_response(
    client, idempotent_headers, request_body
):
    first_body = deepcopy(request_body)
    first_body["payment"]["amount"] = 120

    first = post_contract(client, idempotent_headers, first_body)
    assert first.status_code == 201

    before = snapshot()

    for amount in (120.0, "120.00", "120"):
        retry_body = deepcopy(request_body)
        retry_body["payment"]["amount"] = amount
        retry = post_contract(client, idempotent_headers, retry_body)

        assert retry.status_code == 201
        assert retry.json() == first.json()

    assert snapshot() == before


def test_equivalent_instants_replay_original_response(
    client, idempotent_headers, request_body
):
    madrid_start = datetime.fromisoformat(request_body["start_date"]).astimezone(MADRID)
    utc_start = madrid_start.astimezone(timezone.utc)

    first_body = deepcopy(request_body)
    first_body["start_date"] = madrid_start.isoformat()

    first = post_contract(client, idempotent_headers, first_body)
    assert first.status_code == 201

    before = snapshot()

    retry_body = deepcopy(request_body)
    retry_body["start_date"] = utc_start.isoformat().replace("+00:00", "Z")

    retry = post_contract(client, idempotent_headers, retry_body)

    assert retry.status_code == 201
    assert retry.json() == first.json()
    assert snapshot() == before


def test_replay_returns_original_response_after_contract_status_and_plan_change(
    client, idempotent_headers, request_body
):
    first = post_contract(client, idempotent_headers, request_body)
    assert first.status_code == 201
    original_json = first.json()

    contract_id = original_json["id"]
    latest = (
        ContractStatusHistory.objects.filter(contract_id=contract_id)
        .order_by("-changed_at", "-pk")
        .first()
    )
    ContractStatusHistory.objects.create(
        contract_id=contract_id,
        status=ContractStatus.CANCELLED,
        changed_at=latest.changed_at + timedelta(seconds=1),
        observation="Cancelled after formalization",
    )
    InstalmentPlan.objects.filter(pk=request_body["instalment_plan_id"]).update(
        status=False
    )

    before = snapshot()

    replay = post_contract(client, idempotent_headers, request_body)

    assert replay.status_code == 201
    assert replay.json() == original_json
    assert replay.json()["current_status"] != ContractStatus.CANCELLED
    assert replay.json()["cancellation"] is None
    assert snapshot() == before


def test_different_users_can_use_same_idempotency_key(
    client, auth_headers, request_body
):
    shared_key = f"shared-key-{uuid4()}"
    other_user = get_user_model().objects.create_user(
        username="other-operator-idempotency",
        password="testpass123",
    )
    other_headers = {
        "Authorization": f"Bearer {_create_token(other_user.pk)}",
        "Idempotency-Key": shared_key,
    }
    first_headers = {**auth_headers, "Idempotency-Key": shared_key}

    first = post_contract(client, first_headers, request_body)
    second = post_contract(client, other_headers, shifted_body(request_body, days=120))

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]
    assert Contract.objects.count() == 2
    assert ContractIdempotency.objects.count() == 2


@pytest.mark.parametrize(
    ("first_key", "second_key"),
    [
        ("contract-key-alpha", "CONTRACT-KEY-ALPHA"),
        ("clave-a", "clave-á"),
        ("key one", "key  one"),
    ],
)
def test_key_is_sensitive_to_case_accents_and_internal_spaces(
    client, auth_headers, request_body, first_key, second_key
):
    first = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": first_key},
        request_body,
    )
    second = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": second_key},
        shifted_body(request_body, days=120),
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]
    assert ContractIdempotency.objects.count() == 2


def test_outer_whitespace_is_stripped_on_idempotency_key(
    client, auth_headers, request_body
):
    base_key = f"trimmed-key-{uuid4()}"
    first = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": f"  {base_key}  "},
        request_body,
    )
    assert first.status_code == 201

    before = snapshot()

    second = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": base_key},
        request_body,
    )

    assert second.status_code == 201
    assert second.json() == first.json()
    assert snapshot() == before


@pytest.mark.parametrize("invalid_key", ["", "   ", "\t\n", "x" * 256])
def test_invalid_idempotency_key_returns_422_without_writes(
    client, auth_headers, request_body, invalid_key
):
    before = snapshot()

    response = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": invalid_key},
        request_body,
    )

    assert response.status_code == 422
    assert snapshot() == before


def test_max_length_255_idempotency_key_after_strip_is_accepted(
    client, auth_headers, request_body
):
    key_255 = "k" * 255
    response = post_contract(
        client,
        {**auth_headers, "Idempotency-Key": f" {key_255} "},
        request_body,
    )

    assert response.status_code == 201
    assert ContractIdempotency.objects.count() == 1
    assert ContractIdempotency.objects.get().idempotency_key_hash == (
        hash_idempotency_key(key_255)
    )


def test_failed_request_can_be_retried(client, idempotent_headers, request_body):
    before = snapshot()

    with patch(
        "api.services.contract_service.register_payment",
        side_effect=RuntimeError("Simulated payment failure"),
    ):
        failed = post_contract(client, idempotent_headers, request_body)

    assert failed.status_code == 500
    assert snapshot() == before
    assert ContractIdempotency.objects.count() == 0

    retry = post_contract(client, idempotent_headers, request_body)

    assert retry.status_code == 201
    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2
    assert ContractIdempotency.objects.count() == 1


@pytest.mark.parametrize(
    "target",
    [
        "api.routers.contracts.serialize_contract",
        "api.services.contract_service.register_payment",
    ],
)
def test_failure_rolls_back_all_four_tables(
    client, idempotent_headers, request_body, target
):
    before = snapshot()

    with patch(target, side_effect=RuntimeError("Simulated failure")):
        response = post_contract(client, idempotent_headers, request_body)

    assert response.status_code == 500
    assert snapshot() == before


def test_business_rejection_rolls_back_idempotency_reservation(
    client, idempotent_headers, request_body
):
    InstalmentPlan.objects.filter(pk=request_body["instalment_plan_id"]).update(
        status=False
    )
    before = snapshot()

    response = post_contract(client, idempotent_headers, request_body)

    assert response.status_code == 409
    assert snapshot() == before


def test_different_keys_do_not_allow_overlap(client, idempotent_headers, request_body):
    first = post_contract(client, idempotent_headers, request_body)

    assert first.status_code == 201

    before = snapshot()

    other_headers = {
        **idempotent_headers,
        "Idempotency-Key": str(uuid4()),
    }

    second = post_contract(client, other_headers, request_body)

    assert second.status_code == 409
    assert snapshot() == before


def test_successful_retry_does_not_duplicate_records(
    client, idempotent_headers, request_body
):
    first = post_contract(client, idempotent_headers, request_body)

    assert first.status_code == 201

    before = snapshot()

    for _ in range(3):
        retry = post_contract(client, idempotent_headers, request_body)

        assert retry.status_code == 201
        assert retry.json() == first.json()

    assert snapshot() == before
    assert Contract.objects.count() == 1
    assert Payment.objects.count() == 1
    assert ContractStatusHistory.objects.count() == 2
    assert ContractIdempotency.objects.count() == 1


def test_post_without_idempotency_key_does_not_create_idempotency_record(
    client, auth_headers, request_body
):
    response = post_contract(client, auth_headers, request_body)

    assert response.status_code == 201
    assert Contract.objects.count() == 1
    assert ContractIdempotency.objects.count() == 0


def test_get_contract_does_not_write_to_any_table_including_idempotency(
    client, idempotent_headers, request_body
):
    created = post_contract(client, idempotent_headers, request_body)
    assert created.status_code == 201
    contract_id = created.json()["id"]

    before = snapshot()

    group, _ = Group.objects.get_or_create(name="Empleados")
    perm = Permission.objects.get(
        content_type__app_label="api", codename="view_contract"
    )
    group.permissions.add(perm)
    viewer = get_user_model().objects.create_user(
        username="idem_contract_viewer", password="Password123!"
    )
    viewer.groups.add(group)
    viewer_headers = {
        "Authorization": f"Bearer {_create_token(viewer.pk)}",
        "Idempotency-Key": str(uuid4()),
    }

    response = client.get(
        f"{URL}/{contract_id}",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    assert response.json() == created.json()
    assert snapshot() == before
