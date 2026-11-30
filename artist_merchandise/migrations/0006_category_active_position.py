from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("artist_merchandise", "0005_order_platform_percent")]
    operations = [
        migrations.AddField(model_name="category", name="active", field=models.BooleanField(default=True)),
        migrations.AddField(model_name="category", name="position", field=models.PositiveIntegerField(default=0)),
    ]
