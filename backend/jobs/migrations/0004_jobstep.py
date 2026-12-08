from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    dependencies = [("jobs", "0003_retryrequest")]

    operations = [
        migrations.CreateModel(
            name="JobStep",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("step_id", models.CharField(max_length=64)),
                ("step_type", models.CharField(default="PYTHON", max_length=16)),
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
                ("attempt_number", models.PositiveIntegerField()),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("heartbeat_at", models.DateTimeField(blank=True, null=True)),
                ("error_code", models.CharField(blank=True, max_length=64, null=True)),
                ("error_message", models.CharField(blank=True, max_length=512, null=True)),
                ("result", models.JSONField(blank=True, null=True)),
                ("trace_id", models.CharField(blank=True, max_length=32, null=True)),
                (
                    "execution",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="steps",
                        to="jobs.jobattempt",
                    ),
                ),
                (
                    "job",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="steps",
                        to="jobs.job",
                    ),
                ),
            ],
            options={"db_table": "jobs_step"},
        ),
        migrations.AddConstraint(
            model_name="jobstep",
            constraint=models.UniqueConstraint(
                fields=("execution", "step_id"), name="jobs_step_execution_step"
            ),
        ),
    ]
