from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("market_data", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="instrument",
            name="instrument_type",
            field=models.CharField(
                choices=[("STOCK", "Stock"), ("ETF", "ETF"), ("US_EQUITY", "US equity")],
                max_length=16,
            ),
        ),
    ]
