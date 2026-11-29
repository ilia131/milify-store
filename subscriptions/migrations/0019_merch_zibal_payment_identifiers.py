from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0018_wallettransaction_merchandise_return_and_more")]

    operations = [
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.UniqueConstraint(
                fields=["authority"],
                condition=models.Q(purpose="MERCH_ZIBAL") & ~models.Q(authority=""),
                name="unique_merch_zibal_authority",
            ),
        ),
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.UniqueConstraint(
                fields=["ref_id"],
                condition=models.Q(purpose="MERCH_ZIBAL") & ~models.Q(ref_id=""),
                name="unique_merch_zibal_reference",
            ),
        ),
    ]
