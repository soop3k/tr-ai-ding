from decimal import Decimal

from django.db import models
from django.db.models import F, Q

MONEY_DIGITS = 24
MONEY_SCALE = 12


class BudgetBucket(models.Model):
    class Kind(models.TextChoices):
        DAY = "DAY", "Day"
        MONTH = "MONTH", "Month"

    kind = models.CharField(max_length=5, choices=Kind.choices)
    starts_on = models.DateField()
    reserved_usd = models.DecimalField(
        max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE, default=Decimal(0)
    )
    spent_usd = models.DecimalField(
        max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE, default=Decimal(0)
    )
    uncertain_usd = models.DecimalField(
        max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE, default=Decimal(0)
    )

    class Meta:
        db_table = "llm_budget_bucket"
        constraints = [
            models.UniqueConstraint(fields=["kind", "starts_on"], name="llm_unique_budget_period"),
            models.CheckConstraint(
                condition=Q(kind="DAY") | Q(kind="MONTH", starts_on__day=1),
                name="llm_valid_budget_period",
            ),
            models.CheckConstraint(
                condition=Q(reserved_usd__gte=0, spent_usd__gte=0, uncertain_usd__gte=0),
                name="llm_nonnegative_budget",
            ),
        ]


class Usage(models.Model):
    class State(models.TextChoices):
        RESERVED = "RESERVED", "Reserved"
        UNKNOWN = "UNKNOWN", "Unknown charge"
        CHARGED = "CHARGED", "Charge settled"
        NON_CHARGE = "NON_CHARGE", "Confirmed no charge"

    invocation_id = models.UUIDField(primary_key=True, editable=False)
    run_id = models.UUIDField()
    job_id = models.UUIDField()
    step_key = models.CharField(max_length=64)
    generation = models.PositiveIntegerField()
    attempt = models.PositiveIntegerField()
    route_index = models.PositiveSmallIntegerField()
    provider = models.CharField(max_length=64)
    model = models.CharField(max_length=128)
    actual_model = models.CharField(max_length=128, null=True, blank=True)
    trace_id = models.CharField(max_length=32, null=True, blank=True)
    config_version = models.CharField(max_length=64, blank=True)
    pricing_version = models.CharField(max_length=64)
    input_usd_per_million = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE)
    output_usd_per_million = models.DecimalField(
        max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE
    )
    max_prompt_tokens = models.PositiveIntegerField()
    max_completion_tokens = models.PositiveIntegerField()
    daily_bucket = models.ForeignKey(BudgetBucket, on_delete=models.PROTECT, related_name="+")
    monthly_bucket = models.ForeignKey(BudgetBucket, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=State.choices)
    reserved_usd = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE)
    settled_usd = models.DecimalField(
        max_digits=MONEY_DIGITS, decimal_places=MONEY_SCALE, null=True
    )
    prompt_tokens = models.PositiveIntegerField(null=True)
    completion_tokens = models.PositiveIntegerField(null=True)
    duration_ms = models.PositiveIntegerField(null=True)
    created_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "llm_usage"
        indexes = [
            models.Index(fields=["job_id", "-created_at"], name="llm_job_usage_recent"),
            models.Index(fields=["model", "-created_at"], name="llm_model_usage_recent"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["run_id", "step_key", "generation", "attempt", "route_index"],
                name="llm_unique_logical_invocation",
            ),
            models.CheckConstraint(
                condition=~Q(daily_bucket=F("monthly_bucket")), name="llm_distinct_period_buckets"
            ),
            models.CheckConstraint(
                condition=Q(
                    generation__gt=0,
                    attempt__gt=0,
                    reserved_usd__gt=0,
                    max_prompt_tokens__gt=0,
                    max_completion_tokens__gt=0,
                    input_usd_per_million__gte=0,
                    output_usd_per_million__gte=0,
                ),
                name="llm_valid_invocation_amounts",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="RESERVED", settled_usd__isnull=True, finished_at__isnull=True)
                    | Q(status="UNKNOWN", settled_usd__isnull=True, finished_at__isnull=False)
                    | Q(
                        status="CHARGED",
                        settled_usd__isnull=False,
                        settled_usd__gte=0,
                        prompt_tokens__isnull=False,
                        completion_tokens__isnull=False,
                        finished_at__isnull=False,
                    )
                    | Q(
                        status="NON_CHARGE",
                        settled_usd__isnull=False,
                        settled_usd=0,
                        finished_at__isnull=False,
                    )
                ),
                name="llm_valid_usage_settlement",
            ),
        ]


class CallPayload(models.Model):
    usage = models.OneToOneField(Usage, on_delete=models.CASCADE, primary_key=True)
    instructions = models.TextField()
    input = models.TextField()
    output = models.TextField()
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "llm_call_payload"
