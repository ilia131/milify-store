from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("artist_merchandise", "0004_revenueentry_quantity_revenueentry_tax")]
    operations = [
        migrations.AddField(
            model_name="order",
            name="platform_percent",
            field=models.DecimalField(decimal_places=2, editable=False, max_digits=5, null=True),
        ),
    ]
