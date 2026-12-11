import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="InputSnapshot",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("instrument_id", models.UUIDField(db_index=True)),
                ("evidence", models.JSONField()),
                ("effective_config", models.JSONField()),
                ("content_hash", models.CharField(max_length=64)),
            ],
            options={"db_table": "analysis_ai_input_snapshot"},
        ),
        migrations.CreateModel(
            name="AIAnalysisRun",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("job_id", models.UUIDField(unique=True)),
                (
                    "input_snapshot",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="analysis_run",
                        to="analysis.inputsnapshot",
                    ),
                ),
            ],
            options={"db_table": "analysis_ai_run"},
        ),
        migrations.CreateModel(
            name="TechnicalEffect",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("indicators", models.JSONField()),
                ("content_hash", models.CharField(max_length=64)),
                (
                    "run",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="technical_effect",
                        to="analysis.aianalysisrun",
                    ),
                ),
            ],
            options={"db_table": "analysis_ai_technical_effect"},
        ),
        migrations.CreateModel(
            name="AgentEffect",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("role", models.CharField(max_length=16)),
                ("effective_model", models.CharField(max_length=64)),
                ("validated_report", models.JSONField()),
                ("content_hash", models.CharField(max_length=64)),
                (
                    "run",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="agent_effects",
                        to="analysis.aianalysisrun",
                    ),
                ),
            ],
            options={
                "db_table": "analysis_agent_result",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("run", "role"), name="analysis_agent_role_effect"
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="ReportEffect",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("validated_report", models.JSONField()),
                ("content_hash", models.CharField(max_length=64)),
                (
                    "run",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="report_effect",
                        to="analysis.aianalysisrun",
                    ),
                ),
            ],
            options={"db_table": "analysis_ai_report_effect"},
        ),
    ]
