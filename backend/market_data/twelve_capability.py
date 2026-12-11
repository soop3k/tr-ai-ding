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
PROBE_MIC = "XNGS"
PROBE_CANONICAL_MIC = "XNAS"
PROBE_TIMEZONE = "America/New_York"
MAX_AGE = timedelta(hours=24)


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        raise ValueError
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError
    return parsed


def canonical_twelve_exchange(
    symbol: str, venue: str, currency: str, instrument_type: str, timezone_name: str
) -> str:
    """Only this evidence-backed provider segment maps to the Nasdaq operating MIC."""
    if (symbol, venue, currency, instrument_type, timezone_name) == (
        PROBE_SYMBOL,
        PROBE_MIC,
        "USD",
        InstrumentType.STOCK.value,
        PROBE_TIMEZONE,
    ):
        return PROBE_CANONICAL_MIC
    return venue


def load_twelve_capability(
    instrument: Instrument, provider_venue: str | None = None
) -> tuple[ProviderCapability, ...]:
    if not settings.MARKET_DATA_PROVIDER_CONFIGURED.get(PROVIDER):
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
    if not isinstance(evidence, dict) or evidence.get("provider_venue") != PROBE_MIC:
        return ()
    venue = provider_venue or instrument.exchange
    if (
        (instrument.ticker, venue, instrument.currency, instrument.timezone)
        != (PROBE_SYMBOL, PROBE_MIC, "USD", PROBE_TIMEZONE)
        or instrument.exchange not in {PROBE_CANONICAL_MIC, PROBE_MIC}
        or instrument.instrument_type is not InstrumentType.STOCK
    ):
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
            methodology="TWELVE_RAW_DAILY_EXCHANGE_DATE_V1",
            entitlement="VERIFIED_PROBE_WINDOW",
        ),
    )
