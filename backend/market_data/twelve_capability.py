"""Exact Twelve Data capability evidence from the fenced source-test job."""

from datetime import datetime, timedelta, timezone

from django.conf import settings

from .models import SourceStatus
from .provider_port import (
    Adjustment,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderCapability,
)
from .providers.twelve_data import PROVIDER

PROBE_SYMBOL = "AAPL"
PROBE_MIC = "XNAS"
PROBE_TIMEZONE = "America/New_York"
MAX_AGE = timedelta(hours=24)


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        raise ValueError
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError
    return parsed


def load_twelve_capability(instrument: Instrument) -> tuple[ProviderCapability, ...]:
    if not settings.MARKET_DATA_PROVIDER_CONFIGURED[PROVIDER]:
        return ()
    evidence = (
        SourceStatus.objects.filter(
            provider=PROVIDER,
            market="US",
            feed=Feed.TWELVE_DATA,
            status=SourceStatus.Status.UP,
            checked_at__gte=datetime.now(timezone.utc) - MAX_AGE,
        )
        .values_list("capabilities", flat=True)
        .first()
    )
    if not isinstance(evidence, dict) or not evidence:
        return ()
    if (instrument.ticker, instrument.exchange, instrument.currency, instrument.timezone) != (
        PROBE_SYMBOL,
        PROBE_MIC,
        "USD",
        PROBE_TIMEZONE,
    ) or instrument.instrument_type not in {InstrumentType.STOCK, InstrumentType.US_EQUITY}:
        return ()
    try:
        start = _timestamp(evidence.get("coverage_start"))
        end = _timestamp(evidence.get("coverage_end"))
        opens = evidence.get("observed_daily_opens")
        if not isinstance(opens, list) or not 1 <= len(opens) <= 14:
            return ()
        session_opens = tuple(sorted({_timestamp(value) for value in opens}))
        if not start < end or not all(start <= value < end for value in session_opens):
            return ()
    except (OverflowError, ValueError):
        return ()
    return (
        ProviderCapability(
            provider=PROVIDER,
            instrument=instrument,
            provider_symbol=PROBE_SYMBOL,
            instruments=(instrument.instrument_type,),
            intervals=(Interval.DAY,),
            feeds=(Feed.TWELVE_DATA,),
            adjustments=(Adjustment.RAW,),
            coverage_start=start,
            coverage_end=end,
            session_opens=session_opens,
            entitlement="VERIFIED_PROBE_WINDOW",
        ),
    )
