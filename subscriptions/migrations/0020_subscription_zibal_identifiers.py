from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0019_merch_zibal_payment_identifiers")]

    operations = [
        migrations.RemoveConstraint("payment", "unique_merch_zibal_authority"),
        migrations.RemoveConstraint("payment", "unique_merch_zibal_reference"),
        migrations.AddConstraint(
            "payment", models.UniqueConstraint(
                fields=["authority"],
                condition=models.Q(purpose__in=["MERCH_ZIBAL", "SUBSCRIPTION_ZIBAL"]) & ~models.Q(authority=""),
                name="unique_zibal_authority",
            ),
        ),
        migrations.AddConstraint(
            "payment", models.UniqueConstraint(
                fields=["ref_id"],
                condition=models.Q(purpose__in=["MERCH_ZIBAL", "SUBSCRIPTION_ZIBAL"]) & ~models.Q(ref_id=""),
                name="unique_zibal_reference",
            ),
        ),
    ]
