from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("jobs", "0007_market_import_idempotency")]

    operations = [
        migrations.AlterField(
            model_name="job",
            name="status",
            field=models.CharField(
                choices=[
                    (status, status.title())
                    for status in (
                        "PENDING",
                        "RUNNING",
                        "RETRYING",
                        "COMPLETED",
                        "FAILED",
                        "INTERRUPTED",
                        "CANCELLED",
                    )
                ],
                default="PENDING",
                max_length=16,
            ),
        ),
        *[
            migrations.AlterField(
                model_name=model,
                name="status",
                field=models.CharField(
                    choices=[
                        (status, status.title())
                        for status in (
                            "RUNNING",
                            "COMPLETED",
                            "FAILED",
                            "INTERRUPTED",
                            "CANCELLED",
                        )
                    ],
                    default="RUNNING",
                    max_length=16,
                ),
            )
            for model in ("jobattempt", "jobstep")
        ],
    ]
