"""US-10. Exercise the unmounted router without shared payment tables."""

import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from ninja import Router
from ninja.testing import TestClient
from pydantic import ValidationError

from api.routers.member_payments import register_member_payments
from api.schemas.member_payments import MemberPaymentOut


@pytest.fixture
def history():
    members, payments = Mock(), Mock()
    rows = payments.objects.filter.return_value.order_by.return_value
    row = SimpleNamespace(
        pk=7,
        contract_id=3,
        amount=Decimal("10.50"),
        payment_date=datetime(2026, 1, 2, microsecond=123456, tzinfo=timezone.utc),
    )
    rows.count.return_value = 1
    rows.__getitem__ = Mock(return_value=[row])
    rows.iterator.return_value = iter([row])
    router = Router()
    register_member_payments(
        router, members, payments, lambda user, member_id: user == "allowed"
    )
    return TestClient(router), members, payments, rows


def test_same_payment_in_both_formats(history):
    client, members, payments, rows = history
    page = client.get("/2/payments", auth="allowed").json()
    rows.__getitem__.assert_called_once_with(slice(0, 10))
    download = client.get("/2/payments.csv", auth="allowed")
    assert download["Content-Type"] == "text/csv; charset=utf-8"
    assert list(csv.reader(download.content.decode().splitlines())) == [
        ["payment_id", "contract_id", "amount", "payment_date"],
        ["7", "3", "10.50", "2026-01-02T00:00:00.123456Z"],
    ]
    assert page == {
        "count": 1,
        "items": [
            dict(
                payment_id=7,
                contract_id=3,
                amount="10.50",
                payment_date="2026-01-02T00:00:00.123456Z",
            )
        ],
    }
    members.objects.filter.assert_called_with(pk=2)
    payments.objects.filter.assert_called_with(contract__member_id=2)
    payments.objects.filter.return_value.order_by.assert_called_with(
        "-payment_date", "-pk"
    )


@pytest.mark.parametrize("suffix", ["", ".csv"])
def test_access_before_lookup(history, suffix):
    client, members, payments, _ = history
    path = "/1/payments" + suffix
    assert client.get(path, auth="denied").status_code == 403
    members.objects.filter.assert_not_called()
    members.objects.filter.return_value.exists.return_value = False
    assert client.get(path, auth="allowed").status_code == 404
    payments.objects.filter.assert_not_called()


@pytest.mark.parametrize(
    "path",
    ["/0/payments.csv", "/2/payments?limit=0", "/2/payments?offset=-1", "/x/payments"],
)
def test_invalid_parameters(history, path):
    assert history[0].get(path, auth="allowed").status_code == 422


def test_page_limit_does_not_apply_to_export(history):
    client, _, _, rows = history
    rows.count.return_value = 15
    page = client.get("/2/payments?limit=20&offset=2", auth="allowed").json()
    assert page["count"] == 15
    rows.__getitem__.assert_called_once_with(slice(2, 12))
    client.get("/2/payments.csv", auth="allowed")
    rows.iterator.assert_called_once_with()


def test_empty_history(history):
    client, _, _, rows = history
    rows.count.return_value = 0
    rows.__getitem__.return_value = []
    rows.iterator.return_value = iter([])
    assert client.get("/2/payments", auth="allowed").json() == {"items": [], "count": 0}
    assert client.get("/2/payments.csv", auth="allowed").content == (
        b"payment_id,contract_id,amount,payment_date\r\n"
    )


def test_payment_date_requires_timezone():
    with pytest.raises(ValidationError, match="timezone"):
        MemberPaymentOut(
            payment_id=7,
            contract_id=3,
            amount=Decimal("10.50"),
            payment_date=datetime(2026, 1, 2),
        )


def test_payment_date_normalizes_offset_in_both_formats(history):
    client, _, _, rows = history
    row = rows.__getitem__.return_value[0]
    row.payment_date = datetime(
        2026, 1, 2, 2, 30, 0, 123456, tzinfo=timezone(timedelta(hours=2))
    )
    payment = client.get("/2/payments", auth="allowed").json()["items"][0]
    download = client.get("/2/payments.csv", auth="allowed")
    exported = next(csv.DictReader(download.content.decode().splitlines()))
    assert payment["payment_date"] == "2026-01-02T00:30:00.123456Z"
    assert exported == {key: str(value) for key, value in payment.items()}


@pytest.mark.parametrize("suffix", ["", ".csv"])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("payment_date", datetime(2026, 1, 2)),
        ("amount", "private-invalid-payment-value"),
    ],
)
def test_invalid_payment_output_returns_safe_500(history, caplog, suffix, field, value):
    client, _, _, rows = history
    setattr(rows.__getitem__.return_value[0], field, value)
    response = client.get("/2/payments" + suffix, auth="allowed")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "Content-Disposition" not in response.headers
    assert "Invalid payment output" in caplog.text
    assert "private-invalid-payment-value" not in caplog.text


def test_separate_export_policy_is_enforced_independently():
    members, payments = Mock(), Mock()
    rows = payments.objects.filter.return_value.order_by.return_value
    rows.count.return_value = 0
    rows.__getitem__ = Mock(return_value=[])
    rows.iterator.return_value = iter([])
    router = Router()
    register_member_payments(
        router,
        members,
        payments,
        lambda user, member_id: user in ("viewer", "exporter"),
        can_export=lambda user, member_id: user == "exporter",
    )
    client = TestClient(router)
    assert client.get("/2/payments", auth="viewer").status_code == 200
    assert client.get("/2/payments.csv", auth="viewer").status_code == 403
    assert client.get("/2/payments.csv", auth="exporter").status_code == 200
