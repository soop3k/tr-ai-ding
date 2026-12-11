"""Deterministic local XNYS session intervals for bounded market imports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import exchange_calendars as xcals  # type: ignore[import-untyped]

from .provider_port import Interval


@dataclass(frozen=True, slots=True)
class SessionOpens:
    opens: tuple[datetime, ...]
    verified: bool


def expected_xnys_opens(start: datetime, end: datetime, interval: Interval) -> SessionOpens:
    """Return bar openings for XNYS sessions overlapping the request.

    The library's finite calendar bounds are authoritative. Requests extending
    beyond them are unknown rather than approximated as weekdays.
    """
    calendar = xcals.get_calendar("XNYS")
    tz = timezone.utc
    exchange_tz = ZoneInfo("America/New_York")
    first_date = start.astimezone(exchange_tz).date()
    last_date = (end - timedelta(microseconds=1)).astimezone(exchange_tz).date()
    if first_date < calendar.first_session.date() or last_date > calendar.last_session.date():
        return SessionOpens((), False)

    duration = {
        Interval.MINUTE_5: timedelta(minutes=5),
        Interval.MINUTE_15: timedelta(minutes=15),
        Interval.HOUR_1: timedelta(hours=1),
        Interval.DAY: timedelta(days=1),
    }[interval]
    opens: list[datetime] = []
    sessions = calendar.sessions_in_range(first_date.isoformat(), last_date.isoformat())
    for session in sessions:
        market_open = calendar.session_open(session).to_pydatetime().astimezone(tz)
        market_close = calendar.session_close(session).to_pydatetime().astimezone(tz)
        current = market_open
        while current < market_close:
            bar_end = market_close if interval is Interval.DAY else current + duration
            if bar_end > start and current < end:
                opens.append(current)
            if interval is Interval.DAY:
                break
            current += duration
    return SessionOpens(tuple(opens), True)


def expected_xnys_daily_labels(start: datetime, end: datetime) -> SessionOpens:
    """Map verified XNYS dates to provider daily-bar labels, not opening bells."""
    calendar = xcals.get_calendar("XNYS")
    zone = ZoneInfo("America/New_York")
    first = start.astimezone(zone).date()
    last = (end - timedelta(microseconds=1)).astimezone(zone).date()
    if first < calendar.first_session.date() or last > calendar.last_session.date():
        return SessionOpens((), False)
    labels = (
        datetime.combine(session.date(), time.min, tzinfo=zone).astimezone(timezone.utc)
        for session in calendar.sessions_in_range(first.isoformat(), last.isoformat())
    )
    return SessionOpens(tuple(label for label in labels if start <= label < end), True)
