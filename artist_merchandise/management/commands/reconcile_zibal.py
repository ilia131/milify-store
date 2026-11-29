from django.core.management.base import BaseCommand, CommandError

from artist_merchandise import zibal
from artist_merchandise.models import Order


class Command(BaseCommand):
    help = "Verify unresolved Zibal orders; unresolved inventory holds are preserved."

    def add_arguments(self, parser):
        parser.add_argument("orders", nargs="+")

    def handle(self, *args, **options):
        if not zibal.enabled():
            raise CommandError("Zibal is disabled.")
        pending = Order.objects.filter(
            pk__in=options["orders"], state="RESERVED",
            payment__purpose=zibal.PURPOSE, payment__status="PENDING",
        ).order_by("created_at")
        for pk in pending.values_list("pk", flat=True):
            try:
                order = zibal.verify(pk)
            except zibal.GatewayUnavailable:
                self.stderr.write(f"{pk}: verification unavailable")
            else:
                self.stdout.write(f"{pk}: {order.state}")
