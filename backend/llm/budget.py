"""Durable USD admission and accounting; external calls run after this transaction."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone as utc_timezone
from decimal import ROUND_CEILING, Decimal, localcontext
from typing import Literal
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .models import MONEY_SCALE, BudgetBucket, CallPayload, Usage

_ZERO = Decimal(0)
_USD_QUANTUM = Decimal(1).scaleb(-MONEY_SCALE)
_MAX_USD = Decimal("999999999999.999999999999")
_TOKENS_PER_RATE_UNIT = Decimal(1_000_000)
_MAX_INTEGER = 2_147_483_647
_MAX_ROUTE_INDEX = 32_767
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]*\Z")
_TRACE_ID = re.compile(r"[a-f0-9]{32}\Z")
Settlement = Literal["CHARGED", "NON_CHARGE", "UNKNOWN"]


class BudgetError(Exception):
    """Stable public accounting failure without provider data."""


class BudgetDenied(BudgetError):
    """One or both configured limits do not have sufficient capacity."""


class UnpricedRoute(BudgetError):
    """No usable price is configured for the requested route."""


class InvocationConflict(BudgetError):
    """A replay attempts to change established invocation data."""


class InvalidAccountingInput(BudgetError):
    """A bound, identity, or settlement did not match the typed accounting contract."""


@dataclass(frozen=True)
class InvocationIdentity:
    invocation_id: UUID
    run_id: UUID
    job_id: UUID
    step_key: str
    generation: int
    attempt: int
    route_index: int
    provider: str
    model: str
    trace_id: str | None = None
    config_version: str = ""


@dataclass(frozen=True)
class Pricing:
    version: str
    input_usd_per_million: Decimal
    output_usd_per_million: Decimal


@dataclass(frozen=True)
class BudgetLimits:
    daily_usd: Decimal
    monthly_usd: Decimal


@dataclass(frozen=True)
class SanitizedPayload:
    """Optional safe projections only; never raw provider input, errors, or reasoning."""

    instructions: str
    input: str
    output: str


@dataclass(frozen=True)
class BudgetPeriodStatus:
    starts_on: date
    limit_usd: Decimal
    reserved_usd: Decimal
    spent_usd: Decimal
    uncertain_usd: Decimal

    @property
    def remaining_usd(self) -> Decimal:
        return max(_ZERO, self.limit_usd - self.reserved_usd - self.spent_usd - self.uncertain_usd)


@dataclass(frozen=True)
class BudgetStatus:
    daily: BudgetPeriodStatus
    monthly: BudgetPeriodStatus


def _amount(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite() or not (_ZERO <= value <= _MAX_USD):
        raise InvalidAccountingInput("Invalid USD amount.")
    exact = value.quantize(_USD_QUANTUM)
    if value != exact:
        raise InvalidAccountingInput("Unsupported USD precision.")
    return exact


def _price(pricing: Pricing | None) -> Pricing:
    if pricing is None:
        raise UnpricedRoute("A priced model route is required.")
    try:
        _label(pricing.version, 64)
        input_rate = _amount(pricing.input_usd_per_million)
        output_rate = _amount(pricing.output_usd_per_million)
    except InvalidAccountingInput as exc:
        raise UnpricedRoute("A priced model route is required.") from exc
    if not input_rate and not output_rate:
        raise UnpricedRoute("A priced model route is required.")
    return Pricing(pricing.version, input_rate, output_rate)


def _cost(prompt: int, completion: int, pricing: Pricing) -> Decimal:
    with localcontext() as context:
        context.prec = 48
        amount = (
            (prompt * pricing.input_usd_per_million + completion * pricing.output_usd_per_million)
            / _TOKENS_PER_RATE_UNIT
        ).quantize(_USD_QUANTUM, rounding=ROUND_CEILING)
    return _amount(amount)


def _bounded_int(value: int, *, minimum: int = 0, maximum: int = _MAX_INTEGER) -> None:
    if type(value) is not int or not minimum <= value <= maximum:
        raise InvalidAccountingInput("Invalid model accounting bound.")


def _label(value: str, max_length: int) -> None:
    if not isinstance(value, str) or len(value) > max_length or _LABEL.fullmatch(value) is None:
        raise InvalidAccountingInput("Invalid model accounting label.")


def _validate_identity(identity: InvocationIdentity) -> None:
    if not all(
        isinstance(value, UUID)
        for value in (identity.invocation_id, identity.run_id, identity.job_id)
    ):
        raise InvalidAccountingInput("Invalid model invocation identity.")
    _label(identity.step_key, 64)
    _label(identity.provider, 64)
    _label(identity.model, 128)
    if identity.config_version:
        _label(identity.config_version, 64)
    if identity.trace_id is not None and _TRACE_ID.fullmatch(identity.trace_id) is None:
        raise InvalidAccountingInput("Invalid model invocation trace identifier.")
    _bounded_int(identity.generation, minimum=1)
    _bounded_int(identity.attempt, minimum=1)
    _bounded_int(identity.route_index, maximum=_MAX_ROUTE_INDEX)


def _periods(now: datetime) -> tuple[date, date]:
    day = now.astimezone(utc_timezone.utc).date()
    return day, day.replace(day=1)


def _locked_bucket(kind: str, start: date) -> BudgetBucket:
    bucket, _ = BudgetBucket.objects.select_for_update().get_or_create(kind=kind, starts_on=start)
    return bucket


def _identity_matches(
    row: Usage, identity: InvocationIdentity, pricing: Pricing, prompt: int, completion: int
) -> bool:
    # Trace is observational; a replay can carry a different transport trace.
    # It must not replace the first attempt's recorded trace or gain dispatch.
    return (
        row.invocation_id == identity.invocation_id
        and row.run_id == identity.run_id
        and row.job_id == identity.job_id
        and row.step_key == identity.step_key
        and row.generation == identity.generation
        and row.attempt == identity.attempt
        and row.route_index == identity.route_index
        and row.provider == identity.provider
        and row.model == identity.model
        and row.config_version == identity.config_version
        and row.pricing_version == pricing.version
        and row.input_usd_per_million == pricing.input_usd_per_million
        and row.output_usd_per_million == pricing.output_usd_per_million
        and row.max_prompt_tokens == prompt
        and row.max_completion_tokens == completion
    )


@transaction.atomic(durable=True)
def reserve(
    identity: InvocationIdentity,
    *,
    limits: BudgetLimits,
    pricing: Pricing | None,
    max_prompt_tokens: int,
    max_completion_tokens: int,
) -> bool:
    """Return True only to the initial caller, after the reservation commits.

    Each call creates/locks the day bucket before the month bucket; settlement
    uses the same order. No external I/O may run within this transaction.
    """
    _validate_identity(identity)
    price = _price(pricing)
    _bounded_int(max_prompt_tokens, minimum=1)
    _bounded_int(max_completion_tokens, minimum=1)
    daily_limit = _amount(limits.daily_usd)
    monthly_limit = _amount(limits.monthly_usd)
    estimated = _cost(max_prompt_tokens, max_completion_tokens, price)
    now = timezone.now()
    day, month = _periods(now)
    daily = _locked_bucket(BudgetBucket.Kind.DAY, day)
    monthly = _locked_bucket(BudgetBucket.Kind.MONTH, month)

    logical_key = Q(
        run_id=identity.run_id,
        step_key=identity.step_key,
        generation=identity.generation,
        attempt=identity.attempt,
        route_index=identity.route_index,
    )
    existing = Usage.objects.filter(logical_key | Q(pk=identity.invocation_id)).first()
    if existing is not None:
        if _identity_matches(existing, identity, price, max_prompt_tokens, max_completion_tokens):
            return False
        raise InvocationConflict("Model invocation identity does not match the recorded call.")

    for bucket, limit in ((daily, daily_limit), (monthly, monthly_limit)):
        if bucket.spent_usd + bucket.reserved_usd + bucket.uncertain_usd + estimated > limit:
            raise BudgetDenied("Model spending budget is unavailable.")

    try:
        # The unique keys still cover competing reservations at a UTC
        # period boundary, where the callers may lock different buckets.
        with transaction.atomic():
            Usage.objects.create(
                invocation_id=identity.invocation_id,
                run_id=identity.run_id,
                job_id=identity.job_id,
                step_key=identity.step_key,
                generation=identity.generation,
                attempt=identity.attempt,
                route_index=identity.route_index,
                provider=identity.provider,
                model=identity.model,
                trace_id=identity.trace_id,
                config_version=identity.config_version,
                pricing_version=price.version,
                input_usd_per_million=price.input_usd_per_million,
                output_usd_per_million=price.output_usd_per_million,
                max_prompt_tokens=max_prompt_tokens,
                max_completion_tokens=max_completion_tokens,
                daily_bucket=daily,
                monthly_bucket=monthly,
                status=Usage.State.RESERVED,
                reserved_usd=estimated,
                created_at=now,
            )
    except IntegrityError:
        existing = Usage.objects.filter(logical_key | Q(pk=identity.invocation_id)).first()
        if existing is None:
            raise
        if _identity_matches(existing, identity, price, max_prompt_tokens, max_completion_tokens):
            return False
        raise InvocationConflict(
            "Model invocation identity does not match the recorded call."
        ) from None

    for bucket in (daily, monthly):
        bucket.reserved_usd += estimated
        bucket.save(update_fields=["reserved_usd"])
    return True


@transaction.atomic(durable=True)
def settle(
    invocation_id: UUID,
    *,
    outcome: Settlement,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    duration_ms: int | None = None,
    actual_model: str | None = None,
    payload: SanitizedPayload | None = None,
    payload_retention_days: int = 30,
) -> None:
    """Record known usage/non-charge, or keep the entire unresolved amount held."""
    if outcome not in ("CHARGED", "NON_CHARGE", "UNKNOWN"):
        raise InvalidAccountingInput("Invalid model settlement state.")
    for value in (prompt_tokens, completion_tokens, duration_ms):
        if value is not None:
            _bounded_int(value)
    if actual_model is not None:
        _label(actual_model, 128)
    if outcome == "CHARGED" and (prompt_tokens is None or completion_tokens is None):
        raise InvalidAccountingInput("Complete usage is required for a known charge.")
    if outcome == "NON_CHARGE" and (
        prompt_tokens not in (0, None) or completion_tokens not in (0, None)
    ):
        raise InvalidAccountingInput("Confirmed no-charge cannot include nonzero token usage.")
    if payload is not None:
        _bounded_int(payload_retention_days, minimum=1, maximum=365)
        for text in (payload.instructions, payload.input, payload.output):
            if not isinstance(text, str) or len(text) > 65_536 or "\x00" in text:
                raise InvalidAccountingInput("Invalid retained model payload.")

    try:
        initial = Usage.objects.only("daily_bucket", "monthly_bucket").get(pk=invocation_id)
    except Usage.DoesNotExist as exc:
        raise InvocationConflict("Model invocation has no reservation.") from exc
    daily = BudgetBucket.objects.select_for_update().get(pk=initial.daily_bucket_id)
    monthly = BudgetBucket.objects.select_for_update().get(pk=initial.monthly_bucket_id)
    row = Usage.objects.select_for_update().get(pk=invocation_id)

    if row.status == outcome:
        if any(
            incoming is not None and incoming != recorded
            for incoming, recorded in (
                (prompt_tokens, row.prompt_tokens),
                (completion_tokens, row.completion_tokens),
                (duration_ms, row.duration_ms),
                (actual_model, row.actual_model),
            )
        ):
            raise InvocationConflict("Replay cannot change model settlement.")
        return
    if row.status in (Usage.State.CHARGED, Usage.State.NON_CHARGE):
        raise InvocationConflict("A finalized model settlement cannot be changed.")

    settled = None
    if outcome == "CHARGED":
        assert prompt_tokens is not None and completion_tokens is not None
        pricing = Pricing(
            row.pricing_version, row.input_usd_per_million, row.output_usd_per_million
        )
        settled = _cost(prompt_tokens, completion_tokens, pricing)
    elif outcome == "NON_CHARGE":
        settled = _ZERO

    for bucket in (daily, monthly):
        if row.status == Usage.State.RESERVED:
            bucket.reserved_usd -= row.reserved_usd
        else:
            bucket.uncertain_usd -= row.reserved_usd
        if settled is None:
            bucket.uncertain_usd += row.reserved_usd
        else:
            # Record actual charge even if it exceeds the estimate. Subsequent
            # admission sees the overage; recording the charge cannot be refused.
            bucket.spent_usd += settled
        bucket.save(update_fields=["reserved_usd", "spent_usd", "uncertain_usd"])

    row.status = outcome
    row.settled_usd = settled
    row.prompt_tokens = prompt_tokens
    row.completion_tokens = completion_tokens
    if duration_ms is not None:
        row.duration_ms = duration_ms
    row.finished_at = timezone.now()
    if actual_model is not None:
        row.actual_model = actual_model
    row.save(
        update_fields=[
            "status",
            "settled_usd",
            "prompt_tokens",
            "completion_tokens",
            "duration_ms",
            "actual_model",
            "finished_at",
        ]
    )
    if payload is not None:
        CallPayload.objects.get_or_create(
            usage=row,
            defaults={
                "instructions": payload.instructions,
                "input": payload.input,
                "output": payload.output,
                "expires_at": row.finished_at + timedelta(days=payload_retention_days),
            },
        )


def budget_status(limits: BudgetLimits) -> BudgetStatus:
    """Read both current UTC periods from one database snapshot."""
    day, month = _periods(timezone.now())
    buckets = {
        bucket.kind: bucket
        for bucket in BudgetBucket.objects.filter(
            Q(kind=BudgetBucket.Kind.DAY, starts_on=day)
            | Q(kind=BudgetBucket.Kind.MONTH, starts_on=month)
        )
    }

    def period(kind: str, starts: date, limit: Decimal) -> BudgetPeriodStatus:
        bucket = buckets.get(kind)
        return BudgetPeriodStatus(
            starts,
            _amount(limit),
            bucket.reserved_usd if bucket else _ZERO,
            bucket.spent_usd if bucket else _ZERO,
            bucket.uncertain_usd if bucket else _ZERO,
        )

    return BudgetStatus(
        daily=period(BudgetBucket.Kind.DAY, day, limits.daily_usd),
        monthly=period(BudgetBucket.Kind.MONTH, month, limits.monthly_usd),
    )


def expire_payloads(*, before: datetime, batch_size: int = 100) -> int:
    """Bounded payload-only expiry; accounting and audit links survive."""
    _bounded_int(batch_size, minimum=1, maximum=1000)
    if timezone.is_naive(before):
        raise InvalidAccountingInput("Model payload expiry requires an aware cutoff.")
    usage_ids = list(
        CallPayload.objects.filter(expires_at__lte=before)
        .order_by("expires_at", "usage_id")
        .values_list("usage_id", flat=True)[:batch_size]
    )
    deleted, _ = CallPayload.objects.filter(usage_id__in=usage_ids, expires_at__lte=before).delete()
    return deleted
