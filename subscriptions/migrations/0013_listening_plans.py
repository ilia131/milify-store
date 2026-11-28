from django.db import migrations, models


def seed_plans(apps, schema_editor):
    Plan = apps.get_model("subscriptions", "SubscriptionPlan")
    for plan_id, name, price, seats in (
        ("87a33a55-571b-464e-b60a-d187d89ab2ee", "Duo Listening", 100000, 2),
        ("bd026ad1-0421-4f68-a6e2-b207268fa532", "Family Listening", 200000, 6),
    ):
        Plan.objects.using(schema_editor.connection.alias).update_or_create(
            pk=plan_id, defaults={
                "name": name, "price": price, "duration_days": 30, "listening_capacity": seats,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0012_preserve_wallet_precision")]
    operations = [
        migrations.AddField(
            model_name="subscriptionplan", name="listening_capacity",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.RunPython(seed_plans, migrations.RunPython.noop),
    ]
