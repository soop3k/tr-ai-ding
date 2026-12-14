from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("market_data", "0003_jobidempotencykey")]

    operations = [
        migrations.CreateModel(
            name="ProviderAdmissionState",
            fields=[
                ("provider", models.CharField(max_length=32, primary_key=True, serialize=False)),
                ("request_starts", models.JSONField(default=list)),
                ("active_slots", models.JSONField(default=dict)),
            ],
            options={"db_table": "market_data_provider_admission"},
        ),
    ]
