from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from django.db import connections

from llm import budget
from llm.budget import (
    BudgetDenied,
    BudgetLimits,
    InvocationConflict,
    InvocationIdentity,
    Pricing,
    SanitizedPayload,
    UnpricedRoute,
)
from llm.models import BudgetBucket, CallPayload, Usage
from tests.b1 import conftest as b1_fixtures

pytestmark = pytest.mark.integration
b1_postgres = b1_fixtures.b1_postgres
PRICING = Pricing("test-v1", Decimal("10000"), Decimal("10000"))
DAY = datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc)
LONG_LIMITS = BudgetLimits(Decimal("10"), Decimal("100"))


@pytest.fixture(autouse=True)
def real_postgres(b1_postgres: str, django_db_blocker) -> Iterator[None]:
    """Reuse the existing migrated, disposable PostgreSQL test resource."""
    url = urlparse(b1_postgres)
    default = connections.databases["default"]
    database = {
        **default,
        "ENGINE": "django.db.backends.postgresql",
        "NAME": url.path.removeprefix("/"),
        "USER": url.username,
        "PASSWORD": url.password,
        "HOST": url.hostname,
        "PORT": url.port,
    }
    with django_db_blocker.unblock():
        connections.close_all()
        connections.databases["default"] = database
        # The pytest Django bootstrap can have initialized the default wrapper.
        if hasattr(connections._connections, "default"):
            del connections._connections.default
        try:
            assert connections["default"].vendor == "postgresql"
            yield
        finally:
            connections.close_all()
            del connections._connections.default
            connections.databases["default"] = default


def identity() -> InvocationIdentity:
    return InvocationIdentity(uuid4(), uuid4(), uuid4(), "technical", 1, 1, 0, "test", "test-model")


def reserve(call: InvocationIdentity, limits: BudgetLimits = LONG_LIMITS) -> bool:
    return budget.reserve(
        call, limits=limits, pricing=PRICING, max_prompt_tokens=50, max_completion_tokens=10
    )


@pytest.mark.parametrize(
    ("daily", "monthly"),
    [("1.00", "3.00"), ("3.00", "1.00")],
    ids=["daily-limit", "monthly-limit"],
)
def test_concurrent_reservations_cannot_oversubscribe_either_limit(daily, monthly):
    gate = Barrier(2)
    limits = BudgetLimits(Decimal(daily), Decimal(monthly))

    def try_reserve() -> bool:
        gate.wait(timeout=10)
        try:
            return reserve(identity(), limits)
        except BudgetDenied:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(try_reserve) for _ in range(2)]
        assert sorted(result.result(timeout=15) for result in results) == [False, True]

    assert Usage.objects.count() == 1
    assert list(BudgetBucket.objects.values_list("reserved_usd", flat=True)) == [
        Decimal("0.60"),
        Decimal("0.60"),
    ]


def test_replay_and_unpriced_routes_fail_closed():
    call = identity()
    with pytest.raises(UnpricedRoute):
        budget.reserve(
            call,
            limits=LONG_LIMITS,
            pricing=None,
            max_prompt_tokens=50,
            max_completion_tokens=10,
        )
    with pytest.raises(BudgetDenied):
        reserve(call, BudgetLimits(Decimal(0), Decimal("100")))
    assert not Usage.objects.exists()

    assert reserve(call)
    assert not reserve(call)
    with pytest.raises(InvocationConflict):
        reserve(replace(call, model="other-model"))
    with pytest.raises(InvocationConflict):
        reserve(replace(call, invocation_id=uuid4()))
    assert Usage.objects.count() == 1


def test_unknown_charges_keep_capacity_and_settle_against_original_periods(monkeypatch):
    monkeypatch.setattr("llm.budget.timezone.now", lambda: DAY)
    call = identity()
    limits = BudgetLimits(Decimal("1.00"), Decimal("1.00"))
    assert reserve(call, limits)

    budget.settle(
        call.invocation_id,
        outcome="UNKNOWN",
        duration_ms=25,
        prompt_tokens=15,
        actual_model="test-model-2026",
    )
    budget.settle(call.invocation_id, outcome="UNKNOWN")
    status = budget.budget_status(limits)
    for period in (status.daily, status.monthly):
        assert period.reserved_usd == 0
        assert period.spent_usd == 0
        assert period.uncertain_usd == Decimal("0.60")
    assert Usage.objects.get(pk=call.invocation_id).settled_usd is None
    with pytest.raises(BudgetDenied):
        reserve(identity(), limits)

    next_month = DAY + timedelta(minutes=2)
    monkeypatch.setattr("llm.budget.timezone.now", lambda: next_month)
    payload = SanitizedPayload(instructions="public instructions", input="visible facts", output="")
    budget.settle(
        call.invocation_id,
        outcome="CHARGED",
        prompt_tokens=15,
        completion_tokens=5,
        payload=payload,
    )
    budget.settle(call.invocation_id, outcome="CHARGED", prompt_tokens=15, completion_tokens=5)
    with pytest.raises(InvocationConflict):
        budget.settle(call.invocation_id, outcome="NON_CHARGE")

    assert all(
        spent == Decimal("0.20") and uncertain == 0
        for spent, uncertain in BudgetBucket.objects.values_list("spent_usd", "uncertain_usd")
    )
    assert budget.budget_status(limits).monthly.spent_usd == 0
    assert CallPayload.objects.filter(usage_id=call.invocation_id).exists()
    assert budget.expire_payloads(before=next_month + timedelta(days=31)) == 1
    persisted = Usage.objects.get(pk=call.invocation_id)
    assert persisted.settled_usd == Decimal("0.20")
    assert persisted.actual_model == "test-model-2026"


def test_definitive_noncharge_releases_reservation_and_known_cost_can_exceed_estimate():
    first = identity()
    second = identity()
    limits = BudgetLimits(Decimal("0.70"), Decimal("0.70"))
    assert reserve(first, limits)
    budget.settle(first.invocation_id, outcome="NON_CHARGE")
    assert reserve(second, limits)
    budget.settle(second.invocation_id, outcome="CHARGED", prompt_tokens=65, completion_tokens=10)
    status = budget.budget_status(limits)
    assert status.daily.spent_usd == status.monthly.spent_usd == Decimal("0.75")
    with pytest.raises(BudgetDenied):
        reserve(identity(), limits)
