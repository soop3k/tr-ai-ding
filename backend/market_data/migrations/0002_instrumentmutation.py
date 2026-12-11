from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("market_data", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="InstrumentMutation",
            fields=[
                ("key", models.UUIDField(primary_key=True, serialize=False)),
                ("request_hash", models.CharField(max_length=64)),
                ("response", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "instrument",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="mutations",
                        to="market_data.instrument",
                    ),
                ),
            ],
            options={"db_table": "market_data_instrument_mutation"},
        )
    ]
