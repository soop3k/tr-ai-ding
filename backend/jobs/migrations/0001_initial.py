from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Job",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("job_type", models.CharField(default="SYSTEM_DIAGNOSTIC", max_length=64)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("PENDING", "PENDING"),
                            ("RUNNING", "RUNNING"),
                            ("RETRYING", "RETRYING"),
                            ("COMPLETED", "COMPLETED"),
                            ("FAILED", "FAILED"),
                            ("INTERRUPTED", "INTERRUPTED"),
                        ],
                        default="PENDING",
                        max_length=16,
                    ),
                ),
                ("payload", models.JSONField(default=dict)),
                ("result", models.JSONField(blank=True, null=True)),
                ("progress", models.PositiveSmallIntegerField(default=0)),
                ("current_step", models.CharField(blank=True, max_length=64, null=True)),
                ("correlation_id", models.UUIDField(default=uuid.uuid4)),
                ("active_message_id", models.UUIDField()),
                ("generation", models.PositiveIntegerField(default=1)),
                ("attempt_count", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("heartbeat_at", models.DateTimeField(blank=True, null=True)),
                ("lease_until", models.DateTimeField(blank=True, null=True)),
                ("worker_id", models.CharField(blank=True, max_length=128, null=True)),
                ("active_execution_id", models.UUIDField(blank=True, null=True)),
                ("error_code", models.CharField(blank=True, max_length=64, null=True)),
                ("error_message", models.CharField(blank=True, max_length=512, null=True)),
                ("request_idempotency_key", models.UUIDField(unique=True)),
                ("request_hash", models.CharField(max_length=64)),
                ("config_snapshot", models.JSONField(default=dict)),
            ],
            options={
                "db_table": "jobs_job",
                "indexes": [
                    models.Index(
                        fields=["status", "lease_until"], name="jobs_job_status_lease_9a3e6e_idx"
                    ),
                    models.Index(fields=["-created_at", "id"], name="jobs_job_created_2a1ed1_idx"),
                    models.Index(
                        fields=["status", "finished_at"], name="jobs_job_status_finish_4c8d11_idx"
                    ),
                    models.Index(fields=["correlation_id"], name="jobs_job_correlat_7c4a0d_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Outbox",
            fields=[
                (
                    "message_id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("topic", models.CharField(max_length=128)),
                ("message_key", models.CharField(max_length=128)),
                ("payload", models.JSONField(default=dict)),
                ("headers", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("attempts", models.PositiveIntegerField(default=0)),
                ("last_error", models.CharField(blank=True, max_length=512, null=True)),
                ("claimed_at", models.DateTimeField(blank=True, null=True)),
                ("lease_until", models.DateTimeField(blank=True, null=True)),
            ],
            options={
                "db_table": "messaging_outbox",
                "indexes": [
                    models.Index(
                        fields=["published_at", "created_at"],
                        name="messaging_o_publishe_5f5e51_idx",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="Inbox",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("message_id", models.UUIDField()),
                ("consumer_name", models.CharField(max_length=128)),
                ("processed_at", models.DateTimeField(auto_now_add=True)),
                (
                    "outcome",
                    models.CharField(
                        choices=[
                            ("COMPLETED", "COMPLETED"),
                            ("FAILED", "FAILED"),
                            ("IGNORED", "IGNORED"),
                            ("RETRIED", "RETRIED"),
                        ],
                        max_length=16,
                    ),
                ),
            ],
            options={
                "db_table": "messaging_inbox",
                "indexes": [
                    models.Index(fields=["processed_at"], name="messaging_i_processed_3d70c8_idx")
                ],
            },
        ),
        migrations.CreateModel(
            name="JobAttempt",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("generation", models.PositiveIntegerField()),
                ("attempt_number", models.PositiveIntegerField()),
                ("attempt_in_generation", models.PositiveIntegerField()),
                ("message_id", models.UUIDField()),
                (
                    "trigger",
                    models.CharField(
                        choices=[
                            ("INITIAL", "INITIAL"),
                            ("AUTO_RETRY", "AUTO_RETRY"),
                            ("MANUAL_RETRY", "MANUAL_RETRY"),
                        ],
                        max_length=16,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("RUNNING", "RUNNING"),
                            ("COMPLETED", "COMPLETED"),
                            ("FAILED", "FAILED"),
                            ("INTERRUPTED", "INTERRUPTED"),
                        ],
                        default="RUNNING",
                        max_length=16,
                    ),
                ),
                ("worker_id", models.CharField(max_length=128)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("heartbeat_at", models.DateTimeField(blank=True, null=True)),
                ("trace_id", models.CharField(blank=True, max_length=32, null=True)),
                ("error_code", models.CharField(blank=True, max_length=64, null=True)),
                ("error_message", models.CharField(blank=True, max_length=512, null=True)),
                ("duration_ms", models.PositiveBigIntegerField(blank=True, null=True)),
                (
                    "job",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attempts",
                        to="jobs.job",
                    ),
                ),
            ],
            options={
                "db_table": "jobs_execution",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("job", "attempt_number"), name="jobs_execution_job_attempt"
                    ),
                    models.UniqueConstraint(
                        fields=("job", "generation", "attempt_in_generation"),
                        name="jobs_execution_job_generation_attempt",
                    ),
                ],
            },
        ),
        migrations.AddConstraint(
            model_name="job",
            constraint=models.CheckConstraint(
                condition=models.Q(("progress__gte", 0), ("progress__lte", 100)),
                name="jobs_job_progress_0_100",
            ),
        ),
        migrations.AddConstraint(
            model_name="inbox",
            constraint=models.UniqueConstraint(
                fields=("message_id", "consumer_name"), name="messaging_inbox_message_consumer"
            ),
        ),
    ]
