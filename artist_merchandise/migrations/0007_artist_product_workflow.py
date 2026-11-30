from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("artist_merchandise", "0006_category_active_position")]
    operations = [
        migrations.AlterField(
            model_name="product",
            name="state",
            field=models.CharField(max_length=12, default="DRAFT", choices=[
                ("DRAFT", "Draft"), ("PENDING", "Pending"), ("ARCHIVED", "Archived"),
                ("DELETE_REQ", "Delete Requested"), ("APPROVED", "Approved"), ("REJECTED", "Rejected"),
            ]),
        ),
    ]
