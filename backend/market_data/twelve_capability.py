"""Exact Twelve Data capability evidence from the fenced source-test job."""

from datetime import datetime, timedelta, timezone

from django.conf import settings

from .models import ProviderMapping, SourceStatus
from .provider_port import (
    Adjustment,
    DataRequest,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderCapability,
)
from .providers.twelve_data import PROVIDER

MAX_AGE = timedelta(hours=24)


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        raise ValueError
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError
    return parsed


def canonical_twelve_exchange(
    venue: str, currency: str, instrument_type: str, timezone_name: str
) -> str:
    """Map the Nasdaq Global Select segment to its operating MIC for US equities."""
    if (
        venue == "XNGS"
        and currency == "USD"
        and timezone_name == "America/New_York"
        and instrument_type in {InstrumentType.STOCK, InstrumentType.ETF}
    ):
        return "XNAS"
    return venue


def load_twelve_import_capability(request: DataRequest) -> tuple[ProviderCapability, ...]:
    """Allow a bounded provider fetch for an exact, registered listing."""
    instrument = request.instrument
    if (
        request.feed is not Feed.TWELVE_DATA
        or request.interval is not Interval.DAY
        or request.adjustment is not Adjustment.RAW
        or not settings.MARKET_DATA_PROVIDER_CONFIGURED.get(PROVIDER)
        or not ProviderMapping.objects.filter(
            provider=PROVIDER,
            provider_symbol=request.symbol,
            venue=request.venue,
            verification_status=ProviderMapping.VerificationStatus.VERIFIED,
            instrument__ticker=instrument.ticker,
            instrument__exchange=instrument.exchange,
            instrument__currency=instrument.currency,
            instrument__timezone=instrument.timezone,
            instrument__instrument_type=instrument.instrument_type,
        ).exists()
    ):
        return ()
    return (
        ProviderCapability(
            provider=PROVIDER,
            instrument=instrument,
            provider_symbol=request.symbol,
            instruments=(instrument.instrument_type,),
            intervals=(Interval.DAY,),
            feeds=(Feed.TWELVE_DATA,),
            adjustments=(Adjustment.RAW,),
            methodology="TWELVE_RAW_DAILY_EXCHANGE_DATE_V1",
            entitlement="PROVIDER_RESPONSE_VERIFIED",
        ),
    )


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
    if not isinstance(evidence, dict):
        return ()
    venue = provider_venue or instrument.exchange
    if (
        instrument.ticker,
        venue,
        instrument.currency,
        instrument.timezone,
        instrument.instrument_type,
    ) != (
        evidence.get("provider_symbol"),
        evidence.get("provider_venue"),
        evidence.get("currency"),
        evidence.get("timezone"),
        evidence.get("instrument_type"),
    ) or instrument.exchange not in {
        venue,
        canonical_twelve_exchange(
            venue, instrument.currency, instrument.instrument_type, instrument.timezone
        ),
    }:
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
            provider_symbol=instrument.ticker,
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
