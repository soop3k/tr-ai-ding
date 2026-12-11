from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("technical_analysis", "0001_initial")]
    operations = [
        migrations.AlterField(
            model_name="analysisrun",
            name="status",
            field=models.CharField(
                choices=[
                    ("PENDING", "Pending"),
                    ("RUNNING", "Running"),
                    ("COMPLETED", "Completed"),
                    ("INSUFFICIENT_DATA", "Insufficient data"),
                    ("FAILED", "Failed"),
                ],
                default="PENDING",
                max_length=24,
            ),
        ),
    ]
