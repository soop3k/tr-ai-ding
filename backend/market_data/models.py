from __future__ import annotations

import uuid
from typing import Any

from django.db import models


class Instrument(models.Model):
    class InstrumentType(models.TextChoices):
        STOCK = "STOCK", "Stock"
        ETF = "ETF", "ETF"
        US_EQUITY = "US_EQUITY", "US equity"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticker = models.CharField(max_length=32)
    exchange = models.CharField(max_length=32, help_text="Canonical MIC or venue code")
    currency = models.CharField(max_length=8)
    instrument_type = models.CharField(max_length=16, choices=InstrumentType.choices)
    name = models.CharField(max_length=200)
    timezone = models.CharField(max_length=64, default="UTC")
    isin = models.CharField(max_length=12, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "market_data_instrument"
        constraints = [
            models.UniqueConstraint(
                fields=("ticker", "exchange", "instrument_type"),
                name="market_instrument_identity",
            ),
        ]
        indexes = [
            models.Index(fields=("ticker", "exchange"), name="market_inst_search"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.ticker = self.ticker.strip().upper()
        self.exchange = self.exchange.strip().upper()
        self.currency = self.currency.strip().upper()
        self.instrument_type = self.instrument_type.strip().upper()
        if self.isin:
            self.isin = self.isin.strip().upper()
        super().save(*args, **kwargs)


class InstrumentMutation(models.Model):
    """Idempotency record for explicit instrument registration requests."""

    key = models.UUIDField(primary_key=True)
    request_hash = models.CharField(max_length=64)
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="mutations")

    class Meta:
        db_table = "market_data_instrument_mutation"


class JobIdempotencyKey(models.Model):
    """Idempotency key history retained for accepted market-data jobs."""

    key = models.UUIDField(primary_key=True)
    request_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    job = models.ForeignKey("jobs.Job", on_delete=models.CASCADE, related_name="idempotency_keys")

    class Meta:
        db_table = "market_data_job_idempotency"


class ProviderMapping(models.Model):
    class VerificationStatus(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Unverified"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="mappings")
    provider = models.CharField(max_length=32)
    provider_symbol = models.CharField(max_length=64)
    venue = models.CharField(max_length=32, help_text="Provider venue or exchange identity")
    verification_status = models.CharField(
        max_length=16,
        choices=VerificationStatus.choices,
        default=VerificationStatus.UNVERIFIED,
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "market_data_provider_symbol"
        constraints = [
            models.UniqueConstraint(
                fields=("provider", "provider_symbol", "venue"),
                name="market_provider_symbol",
            ),
            models.UniqueConstraint(
                fields=("instrument", "provider", "venue"),
                name="market_instrument_provider",
            ),
        ]
        indexes = [
            models.Index(fields=("instrument", "provider"), name="market_mapping_lookup"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.provider = self.provider.strip().upper()
        self.provider_symbol = self.provider_symbol.strip().upper()
        self.venue = self.venue.strip().upper()
        super().save(*args, **kwargs)


class SourceStatus(models.Model):
    class Status(models.TextChoices):
        NOT_CONFIGURED = "NOT_CONFIGURED", "Not configured"
        UP = "UP", "Up"
        DEGRADED = "DEGRADED", "Degraded"
        DOWN = "DOWN", "Down"
        UNKNOWN = "UNKNOWN", "Unknown"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=32)
    market = models.CharField(max_length=32, default="US")
    feed = models.CharField(max_length=32, default="iex")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NOT_CONFIGURED)
    checked_at = models.DateTimeField(null=True, blank=True)
    capabilities = models.JSONField(default=dict)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    error_message = models.CharField(max_length=512, null=True, blank=True)
    observed_limits = models.JSONField(default=dict)
    freshness = models.CharField(max_length=32, null=True, blank=True)
    quota_remaining = models.PositiveIntegerField(null=True, blank=True)
    quota_reset_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "market_data_source_status"
        constraints = [
            models.UniqueConstraint(
                fields=("provider", "market", "feed"),
                name="market_source_route_status",
            ),
        ]
        indexes = [
            models.Index(fields=("provider", "market", "feed"), name="market_source_lookup"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.provider = self.provider.strip().upper()
        self.market = self.market.strip().upper()
        self.feed = self.feed.strip().lower()
        super().save(*args, **kwargs)


class ProviderCapability(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=32)
    market = models.CharField(max_length=32, default="US")
    data_type = models.CharField(max_length=32, default="OHLCV")
    interval = models.CharField(max_length=16)
    coverage_start = models.DateTimeField(null=True, blank=True)
    coverage_end = models.DateTimeField(null=True, blank=True)
    freshness = models.CharField(max_length=32, null=True, blank=True)
    feed = models.CharField(max_length=32, default="iex")
    adjustment = models.CharField(max_length=32, default="raw")
    entitlement = models.CharField(max_length=64, null=True, blank=True)
    limits = models.JSONField(default=dict)
    supported = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    adapter_version = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "market_data_provider_capability"
        constraints = [
            models.UniqueConstraint(
                fields=("provider", "market", "data_type", "interval", "feed", "adjustment"),
                name="market_capability_route",
            ),
        ]
        indexes = [
            models.Index(
                fields=("provider", "market", "data_type", "interval"),
                name="market_capability_lookup",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.provider = self.provider.strip().upper()
        self.market = self.market.strip().upper()
        self.data_type = self.data_type.strip().upper()
        self.feed = self.feed.strip().lower()
        self.adjustment = self.adjustment.strip().lower()
        super().save(*args, **kwargs)


class Candle(models.Model):
    id = models.BigAutoField(primary_key=True)
    instrument = models.ForeignKey(Instrument, on_delete=models.PROTECT, related_name="candles")
    interval = models.CharField(max_length=16)
    open_time = models.DateTimeField()
    close_time = models.DateTimeField()
    open = models.DecimalField(max_digits=24, decimal_places=10)
    high = models.DecimalField(max_digits=24, decimal_places=10)
    low = models.DecimalField(max_digits=24, decimal_places=10)
    close = models.DecimalField(max_digits=24, decimal_places=10)
    volume = models.DecimalField(max_digits=30, decimal_places=4, null=True, blank=True)
    currency = models.CharField(max_length=8)
    price_basis = models.CharField(max_length=32, default="PROVIDER")
    provider = models.CharField(max_length=32)
    provider_symbol = models.CharField(max_length=64)
    feed = models.CharField(max_length=32, default="iex")
    adjustment = models.CharField(max_length=32, default="raw")
    delayed = models.BooleanField(default=False)
    stale = models.BooleanField(default=False)
    fetched_at = models.DateTimeField()
    adapter_version = models.CharField(max_length=64, null=True, blank=True)
    is_closed = models.BooleanField(default=True)
    quality_flags = models.JSONField(default=list)

    class Meta:
        db_table = "market_data_candle"
        constraints = [
            models.UniqueConstraint(
                fields=("instrument", "interval", "open_time", "feed", "adjustment"),
                name="market_candle_identity",
            ),
            models.CheckConstraint(
                condition=models.Q(close_time__gt=models.F("open_time")),
                name="market_candle_time_order",
            ),
        ]
        indexes = [
            models.Index(
                fields=("instrument", "interval", "-open_time"),
                name="market_candle_range",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.currency = self.currency.strip().upper()
        self.provider = self.provider.strip().upper()
        self.provider_symbol = self.provider_symbol.strip().upper()
        self.feed = self.feed.strip().lower()
        self.adjustment = self.adjustment.strip().lower()
        super().save(*args, **kwargs)


class ImportRun(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.OneToOneField("jobs.Job", on_delete=models.CASCADE, related_name="market_import")
    instrument = models.ForeignKey(Instrument, on_delete=models.PROTECT, related_name="imports")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    interval = models.CharField(max_length=16)
    provider = models.CharField(max_length=32)
    provider_symbol = models.CharField(max_length=64, null=True, blank=True)
    feed = models.CharField(max_length=32, default="iex")
    adjustment = models.CharField(max_length=32, default="raw")
    requested_from = models.DateTimeField(null=True, blank=True)
    requested_to = models.DateTimeField(null=True, blank=True)
    actual_from = models.DateTimeField(null=True, blank=True)
    actual_to = models.DateTimeField(null=True, blank=True)
    inserted_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    missing_count = models.PositiveIntegerField(default=0)
    providers = models.JSONField(default=list)
    selected_route = models.JSONField(default=dict)
    fallback_decisions = models.JSONField(default=list)
    request_observations = models.JSONField(default=dict)
    checkpoint = models.JSONField(default=dict)
    issues = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "market_data_import_run"
        indexes = [
            models.Index(fields=("instrument", "-created_at"), name="market_import_recent"),
            models.Index(fields=("status", "-created_at"), name="market_import_status"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.provider = self.provider.strip().upper()
        if self.provider_symbol:
            self.provider_symbol = self.provider_symbol.strip().upper()
        self.feed = self.feed.strip().lower()
        self.adjustment = self.adjustment.strip().lower()
        super().save(*args, **kwargs)


class ProviderAdmissionState(models.Model):
    """Bounded coordination state, not market observations or job history."""

    provider = models.CharField(max_length=32, primary_key=True)
    request_starts = models.JSONField(default=list)
    active_slots = models.JSONField(default=dict)

    class Meta:
        db_table = "market_data_provider_admission"


class WatchlistEntry(models.Model):
    """The single local analyst's durable manual watchlist."""

    class MonitorMode(models.TextChoices):
        FULL = "FULL", "Full"
        TECHNICAL = "TECHNICAL", "Technical"
        OFF = "OFF", "Off"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.OneToOneField(
        Instrument, on_delete=models.CASCADE, related_name="watchlist_entry"
    )
    monitor_mode = models.CharField(
        max_length=16, choices=MonitorMode.choices, default=MonitorMode.FULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "market_data_watchlist_entry"
        indexes = [models.Index(fields=("-created_at", "id"), name="watchlist_recent")]


class AppSetting(models.Model):
    """Validated non-secret preferences for the local analyst workspace."""

    key = models.CharField(max_length=32, primary_key=True, default="default")
    values = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "market_data_app_setting"
