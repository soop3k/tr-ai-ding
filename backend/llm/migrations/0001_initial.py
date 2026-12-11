from decimal import Decimal

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="BudgetBucket",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "kind",
                    models.CharField(choices=[("DAY", "Day"), ("MONTH", "Month")], max_length=5),
                ),
                ("starts_on", models.DateField()),
                (
                    "reserved_usd",
                    models.DecimalField(decimal_places=12, default=Decimal("0"), max_digits=24),
                ),
                (
                    "spent_usd",
                    models.DecimalField(decimal_places=12, default=Decimal("0"), max_digits=24),
                ),
                (
                    "uncertain_usd",
                    models.DecimalField(decimal_places=12, default=Decimal("0"), max_digits=24),
                ),
            ],
            options={
                "db_table": "llm_budget_bucket",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("kind", "starts_on"), name="llm_unique_budget_period"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(kind="DAY") | models.Q(kind="MONTH", starts_on__day=1),
                        name="llm_valid_budget_period",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            reserved_usd__gte=0, spent_usd__gte=0, uncertain_usd__gte=0
                        ),
                        name="llm_nonnegative_budget",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Usage",
            fields=[
                (
                    "invocation_id",
                    models.UUIDField(editable=False, primary_key=True, serialize=False),
                ),
                ("run_id", models.UUIDField()),
                ("job_id", models.UUIDField()),
                ("step_key", models.CharField(max_length=64)),
                ("generation", models.PositiveIntegerField()),
                ("attempt", models.PositiveIntegerField()),
                ("route_index", models.PositiveSmallIntegerField()),
                ("provider", models.CharField(max_length=64)),
                ("model", models.CharField(max_length=128)),
                ("actual_model", models.CharField(blank=True, max_length=128, null=True)),
                ("trace_id", models.CharField(blank=True, max_length=32, null=True)),
                ("config_version", models.CharField(blank=True, max_length=64)),
                ("pricing_version", models.CharField(max_length=64)),
                ("input_usd_per_million", models.DecimalField(decimal_places=12, max_digits=24)),
                ("output_usd_per_million", models.DecimalField(decimal_places=12, max_digits=24)),
                ("max_prompt_tokens", models.PositiveIntegerField()),
                ("max_completion_tokens", models.PositiveIntegerField()),
                (
                    "daily_bucket",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="llm.budgetbucket",
                    ),
                ),
                (
                    "monthly_bucket",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="llm.budgetbucket",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("RESERVED", "Reserved"),
                            ("UNKNOWN", "Unknown charge"),
                            ("CHARGED", "Charge settled"),
                            ("NON_CHARGE", "Confirmed no charge"),
                        ],
                        max_length=10,
                    ),
                ),
                ("reserved_usd", models.DecimalField(decimal_places=12, max_digits=24)),
                ("settled_usd", models.DecimalField(decimal_places=12, max_digits=24, null=True)),
                ("prompt_tokens", models.PositiveIntegerField(null=True)),
                ("completion_tokens", models.PositiveIntegerField(null=True)),
                ("duration_ms", models.PositiveIntegerField(null=True)),
                ("created_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField(null=True)),
            ],
            options={
                "db_table": "llm_usage",
                "indexes": [
                    models.Index(fields=["job_id", "-created_at"], name="llm_job_usage_recent"),
                    models.Index(fields=["model", "-created_at"], name="llm_model_usage_recent"),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("run_id", "step_key", "generation", "attempt", "route_index"),
                        name="llm_unique_logical_invocation",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(daily_bucket=models.F("monthly_bucket")),
                        name="llm_distinct_period_buckets",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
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
                            models.Q(
                                status="RESERVED",
                                settled_usd__isnull=True,
                                finished_at__isnull=True,
                            )
                            | models.Q(
                                status="UNKNOWN",
                                settled_usd__isnull=True,
                                finished_at__isnull=False,
                            )
                            | models.Q(
                                status="CHARGED",
                                settled_usd__isnull=False,
                                settled_usd__gte=0,
                                prompt_tokens__isnull=False,
                                completion_tokens__isnull=False,
                                finished_at__isnull=False,
                            )
                            | models.Q(
                                status="NON_CHARGE",
                                settled_usd__isnull=False,
                                settled_usd=0,
                                finished_at__isnull=False,
                            )
                        ),
                        name="llm_valid_usage_settlement",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="CallPayload",
            fields=[
                (
                    "usage",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        serialize=False,
                        to="llm.usage",
                    ),
                ),
                ("instructions", models.TextField()),
                ("input", models.TextField()),
                ("output", models.TextField()),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
            options={"db_table": "llm_call_payload"},
        ),
    ]
