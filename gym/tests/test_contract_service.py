"""Business rules for contract formalization (US-07)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from api.models.contract_status import ContractStatus
from api.services import contract_service


MADRID = ZoneInfo("Europe/Madrid")


def local_datetime(year, month, day, hour=10):
    return datetime(year, month, day, hour, tzinfo=MADRID)


@pytest.mark.parametrize(
    "start, months, expected",
    [
        ((2026, 12, 16), 1, (2027, 1, 16)),
        ((2026, 12, 16), 3, (2027, 3, 16)),
        ((2026, 12, 16), 12, (2027, 12, 16)),
        ((2027, 1, 31), 1, (2027, 2, 28)),
        ((2028, 1, 31), 1, (2028, 2, 29)),
        ((2027, 1, 31), 2, (2027, 3, 31)),
        ((2027, 8, 31), 1, (2027, 9, 30)),
    ],
)
def test_end_date_uses_calendar_months(start, months, expected):
    result = contract_service.calculate_end_date(
        local_datetime(*start),
        months,
    )

    assert result == local_datetime(*expected)


def test_end_date_preserves_local_time_across_dst():
    start = local_datetime(2027, 3, 15)

    result = contract_service.calculate_end_date(start, 1)

    assert result == local_datetime(2027, 4, 15)
    assert result.hour == start.hour
    assert result.utcoffset() != start.utcoffset()


@pytest.mark.parametrize("months", [0, -1])
def test_invalid_duration_is_rejected(months):
    with pytest.raises(ValueError):
        contract_service.calculate_end_date(
            local_datetime(2026, 12, 16),
            months,
        )


def test_naive_start_datetime_is_rejected():
    with pytest.raises(ValueError):
        contract_service.calculate_end_date(
            datetime(2026, 12, 16, 10),
            1,
        )


def test_start_on_formalization_day_is_allowed():
    contract_service.validate_start_date(
        local_datetime(2026, 12, 16, 8),
        local_datetime(2026, 12, 16, 12),
    )


def test_future_start_is_allowed():
    contract_service.validate_start_date(
        local_datetime(2026, 12, 17),
        local_datetime(2026, 12, 16),
    )


def test_start_before_formalization_day_is_rejected():
    with pytest.raises(ValueError):
        contract_service.validate_start_date(
            local_datetime(2026, 12, 15),
            local_datetime(2026, 12, 16),
        )


def test_paid_contract_starting_today_is_active():
    result = contract_service.initial_paid_status(
        local_datetime(2026, 12, 16, 8),
        local_datetime(2026, 12, 16, 12),
    )

    assert result == ContractStatus.ACTIVE


def test_paid_contract_starting_later_today_is_active():
    result = contract_service.initial_paid_status(
        local_datetime(2026, 12, 16, 18),
        local_datetime(2026, 12, 16, 12),
    )

    assert result == ContractStatus.ACTIVE


def test_paid_contract_starting_tomorrow_is_pending():
    result = contract_service.initial_paid_status(
        local_datetime(2026, 12, 17),
        local_datetime(2026, 12, 16),
    )

    assert result == ContractStatus.PENDING_START
