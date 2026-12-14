from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("jobs", "0008_analysis_cancellation")]

    operations = [
        migrations.AlterField(
            model_name="processheartbeat",
            name="role",
            field=models.CharField(
                choices=[
                    ("worker", "Worker"),
                    ("market-worker", "Market Worker"),
                    ("analysis-worker", "Analysis Worker"),
                    ("outbox", "Outbox Publisher"),
                ],
                max_length=32,
                primary_key=True,
                serialize=False,
            ),
        ),
    ]
