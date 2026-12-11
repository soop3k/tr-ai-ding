from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("market_data", "0002_instrumentmutation"),
        ("market_data", "0002_alter_instrument_instrument_type"),
    ]

    operations = [
        migrations.CreateModel(
            name="JobIdempotencyKey",
            fields=[
                ("key", models.UUIDField(primary_key=True, serialize=False)),
                ("request_hash", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "job",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="idempotency_keys",
                        to="jobs.job",
                    ),
                ),
            ],
            options={"db_table": "market_data_job_idempotency"},
        )
    ]
