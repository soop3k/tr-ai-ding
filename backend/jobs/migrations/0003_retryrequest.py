from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        (
            "jobs",
            "0002_rename_messaging_i_processed_3d70c8_idx_messaging_i_process_b850ee_idx_and_more",
        )
    ]

    operations = [
        migrations.CreateModel(
            name="RetryRequest",
            fields=[
                ("key", models.UUIDField(primary_key=True, serialize=False)),
                ("generation", models.PositiveIntegerField()),
                ("response", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "job",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="retry_requests",
                        to="jobs.job",
                    ),
                ),
            ],
            options={"db_table": "jobs_retry_request"},
        ),
    ]
