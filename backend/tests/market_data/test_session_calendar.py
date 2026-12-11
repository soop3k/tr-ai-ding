from datetime import datetime, timezone

import exchange_calendars as xcals
import pytest

from market_data.provider_port import Interval
from market_data.session_calendar import expected_xnys_opens


def utc(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


@pytest.mark.unit
def test_xnys_holiday_has_verified_empty_schedule():
    schedule = expected_xnys_opens(
        utc("2024-11-28T00:00:00"), utc("2024-11-29T00:00:00"), Interval.DAY
    )

    assert schedule.verified
    assert schedule.opens == ()


@pytest.mark.unit
def test_early_close_ends_expected_intraday_bars_at_actual_session_close():
    schedule = expected_xnys_opens(
        utc("2024-11-29T00:00:00"), utc("2024-11-30T00:00:00"), Interval.MINUTE_5
    )

    assert schedule.verified
    assert len(schedule.opens) == 42
    assert schedule.opens[0] == utc("2024-11-29T14:30:00")
    assert schedule.opens[-1] == utc("2024-11-29T17:55:00")


@pytest.mark.unit
def test_regular_session_has_gap_opportunities_at_each_expected_bar_open():
    schedule = expected_xnys_opens(
        utc("2024-11-26T14:30:00"), utc("2024-11-26T21:00:00"), Interval.MINUTE_5
    )

    assert schedule.verified
    assert len(schedule.opens) == 78
    assert schedule.opens[0] == utc("2024-11-26T14:30:00")
    assert schedule.opens[-1] == utc("2024-11-26T20:55:00")


@pytest.mark.unit
def test_partial_request_returns_only_overlapping_bar_intervals():
    schedule = expected_xnys_opens(
        utc("2024-11-29T17:00:00"), utc("2024-11-29T17:15:00"), Interval.MINUTE_5
    )

    assert schedule.opens == tuple(utc(f"2024-11-29T17:{minute:02d}:00") for minute in (0, 5, 10))


@pytest.mark.unit
def test_dates_outside_calendar_bounds_are_unknown_not_weekday_estimates():
    calendar = xcals.get_calendar("XNYS")
    start = calendar.last_session.date()
    out_of_range = datetime.combine(start, datetime.min.time(), timezone.utc)
    out_of_range = out_of_range.replace(year=out_of_range.year + 1)

    schedule = expected_xnys_opens(out_of_range, out_of_range.replace(hour=1), Interval.DAY)

    assert not schedule.verified
    assert schedule.opens == ()


@pytest.mark.unit
def test_xnys_daily_provider_labels_use_exchange_midnight_across_dst():
    from market_data.session_calendar import expected_xnys_daily_labels

    schedule = expected_xnys_daily_labels(
        utc("2024-03-08T00:00:00"),
        utc("2024-03-12T00:00:00"),
    )

    assert schedule.verified
    assert schedule.opens == (utc("2024-03-08T05:00:00"), utc("2024-03-11T04:00:00"))


@pytest.mark.unit
def test_xnys_midnight_daily_label_counts_even_before_the_opening_bell():
    from market_data.session_calendar import expected_xnys_daily_labels

    start = utc("2024-11-26T05:00:00")
    schedule = expected_xnys_daily_labels(start, utc("2024-11-26T12:00:00"))

    assert schedule.verified
    assert schedule.opens == (start,)
