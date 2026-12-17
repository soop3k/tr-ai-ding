import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("market_data", "0004_provideradmissionstate")]

    operations = [
        migrations.CreateModel(
            name="AppSetting",
            fields=[
                (
                    "key",
                    models.CharField(
                        default="default", max_length=32, primary_key=True, serialize=False
                    ),
                ),
                ("values", models.JSONField(default=dict)),
                ("version", models.PositiveIntegerField(default=1)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "market_data_app_setting"},
        ),
        migrations.CreateModel(
            name="WatchlistEntry",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "monitor_mode",
                    models.CharField(
                        choices=[("FULL", "Full"), ("TECHNICAL", "Technical"), ("OFF", "Off")],
                        default="FULL",
                        max_length=16,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "instrument",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="watchlist_entry",
                        to="market_data.instrument",
                    ),
                ),
            ],
            options={
                "db_table": "market_data_watchlist_entry",
                "indexes": [models.Index(fields=["-created_at", "id"], name="watchlist_recent")],
            },
        ),
    ]
