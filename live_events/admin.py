from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Sum
from django.template.response import TemplateResponse
from django.urls import path
from rest_framework.exceptions import ValidationError

from .models import CommissionPolicy, FinanceAudit, LiveEvent, Ticket, TicketOrder
from .services import audit, change_event_state, refund


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CommissionPolicy)
class CommissionPolicyAdmin(ReadOnlyAdmin):
    list_display = ("platform_percent", "artist_percent", "effective_at", "changed_by", "created_at")
    fields = ("platform_percent", "effective_at", "note")

    @admin.display(description="Artist %")
    def artist_percent(self, obj):
        return 100 - obj.platform_percent

    def has_add_permission(self, request):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.changed_by = request.user
        super().save_model(request, obj, form, change)
        audit(request.user, "commission_changed", obj)


def event_action(state, description):
    @admin.action(description=description, permissions=["event_operations"])
    def transition(modeladmin, request, queryset):
        if not modeladmin.has_event_operations_permission(request):
            raise PermissionDenied()
        for event in queryset.iterator():
            try:
                change_event_state(request.user, event.pk, state)
            except ValidationError as exc:
                modeladmin.message_user(request, f"{event.pk}: {exc.detail}", level=messages.ERROR)
            else:
                modeladmin.message_user(request, f"{event.pk}: {state}", level=messages.SUCCESS)

    transition.__name__ = "transition_" + state.lower()
    return transition


@admin.register(LiveEvent)
class LiveEventAdmin(ReadOnlyAdmin):
    list_display = ("title", "artist", "state", "starts_at")
    list_filter = ("state", "online")
    search_fields = ("title", "artist__artistname")
    actions = [
        event_action("PUBLISHED", "Approve publication"),
        event_action("REJECTED", "Reject publication"),
        event_action("DRAFT", "Return rejected event to draft"),
        event_action("SALES_OPEN", "Open ticket sales"),
        event_action("SALES_CLOSED", "Close ticket sales"),
        event_action("COMPLETED", "Complete event"),
        event_action("CANCELLED", "Cancel event"),
    ]

    def has_event_operations_permission(self, request):
        return request.user.is_superuser


@admin.register(TicketOrder)
class TicketOrderAdmin(ReadOnlyAdmin):
    list_display = ("id", "event", "state", "total", "platform_amount", "artist_amount")
    list_filter = ("state", "event")
    search_fields = ("id", "payment__id", "user__email")
    actions = ["refund_orders"]
    change_list_template = "admin/live_events/ticketorder/change_list.html"

    def has_finance_permission(self, request):
        return request.user.is_superuser

    @admin.action(description="Refund eligible orders to Wallet", permissions=["finance"])
    def refund_orders(self, request, queryset):
        if not self.has_finance_permission(request):
            raise PermissionDenied()
        for order in queryset.iterator():
            try:
                refund(request.user, order.pk)
            except ValidationError as exc:
                self.message_user(request, f"{order.pk}: {exc.detail}", level=messages.ERROR)
            else:
                self.message_user(request, f"{order.pk}: refund recorded", level=messages.SUCCESS)

    def get_urls(self):
        return [path("revenue/", self.admin_site.admin_view(self.revenue), name="live_events_revenue"), *super().get_urls()]

    def revenue(self, request):
        if not self.has_finance_permission(request):
            raise PermissionDenied()
        paid = TicketOrder.objects.filter(state=TicketOrder.State.PAID)
        totals = paid.aggregate(gross=Sum("total"), platform=Sum("platform_amount"), artist=Sum("artist_amount"))
        artists = paid.values("event__artist_id", "event__artist__artistname").annotate(
            gross=Sum("total"), platform=Sum("platform_amount"), artist=Sum("artist_amount"),
        ).order_by("event__artist_id")
        return TemplateResponse(request, "admin/live_events/ticketorder/revenue.html", {
            **self.admin_site.each_context(request), "title": "Net ticket revenue (toman)",
            "totals": totals, "artists": Paginator(artists, 50).get_page(request.GET.get("page")),
        })


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = ("token", "order", "used_at")


@admin.register(FinanceAudit)
class FinanceAuditAdmin(ReadOnlyAdmin):
    list_display = ("actor", "action", "reference", "created_at")
