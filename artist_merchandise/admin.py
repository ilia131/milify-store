from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from rest_framework.exceptions import ValidationError

from live_events.admin import ReadOnlyAdmin
from live_events.services import audit

from .models import Category, CommissionPolicy, CustomerAddress, Order, OrderLine, OrderStatusHistory, Product, ReturnRequest, RevenueEntry, Shipment, Store, TaxPolicy, Variant, VariantChange
from .services import refund, shipment_transition
from .returns import transition as transition_return


def product_action(state, active, label):
    @admin.action(description=label, permissions=["moderate"])
    def moderation(modeladmin, request, queryset):
        if not request.user.is_superuser:
            raise PermissionDenied()
        for pk in queryset.values_list("pk", flat=True):
            with transaction.atomic():
                product = Product.objects.select_for_update().get(pk=pk)
                if state == "APPROVED" and not product.variants.filter(active=True).exists():
                    modeladmin.message_user(request, f"{pk}: active SKU required.", messages.ERROR)
                    continue
                product.state = state
                product.active = active
                product.save(update_fields=["state", "active", "updated_at"])
                audit(request.user, "merch_product_" + state.lower(), product)

    moderation.__name__ = "set_" + state.lower()
    return moderation


@admin.register(Product)
class ProductAdmin(ReadOnlyAdmin):
    list_display = ("title", "store", "state", "active")
    list_filter = ("state", "active", "category")
    search_fields = ("title", "variants__sku")
    actions = [
        product_action("APPROVED", True, "Approve and activate selected products"),
        product_action("REJECTED", False, "Reject selected products"),
        product_action("DRAFT", False, "Disable selected products"),
    ]

    def has_moderate_permission(self, request):
        return request.user.is_superuser


@admin.register(CommissionPolicy)
class CommissionAdmin(ReadOnlyAdmin):
    fields = ("platform_percent", "effective_at", "description")
    list_display = ("platform_percent", "effective_at", "created_by", "created_at")

    def has_add_permission(self, request):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.created_by = request.user
        super().save_model(request, obj, form, change)
        audit(request.user, "merch_commission_change", obj)


@admin.register(Order)
class OrderAdmin(ReadOnlyAdmin):
    list_display = ("id", "user", "state", "total", "payment", "created_at")
    search_fields = ("id", "user__email", "payment__id")
    list_filter = ("state",)
    actions = ["refund_wallet"]

    def has_finance_permission(self, request):
        return request.user.is_superuser

    @admin.action(description="Refund eligible returned orders to Wallet", permissions=["finance"])
    def refund_wallet(self, request, queryset):
        if not self.has_finance_permission(request):
            raise PermissionDenied()
        for order in queryset.iterator():
            try:
                refund(request.user, order.pk)
            except ValidationError as exc:
                self.message_user(request, f"{order.pk}: {exc.detail}", messages.ERROR)


@admin.register(Variant)
class VariantAdmin(ReadOnlyAdmin):
    list_display = ("sku", "product", "stock", "original_price", "selling_price", "cost_price",
                    "artist_estimated_profit", "estimated_profit", "needs_review")
    search_fields = ("sku", "product__title")


@admin.register(RevenueEntry)
class RevenueAdmin(ReadOnlyAdmin):
    list_display = ("line", "kind", "gross", "profit", "platform_share", "artist_share", "settlement_status")
    list_filter = ("kind", "settlement_status", "line__shipment__store")


admin.site.register(Category)
admin.site.register([OrderLine, VariantChange, CustomerAddress, OrderStatusHistory], ReadOnlyAdmin)


@admin.register(Store)
class StoreAdmin(ReadOnlyAdmin):
    list_display = ("name", "artist", "active")
    actions = ["disable", "enable"]

    def has_moderate_permission(self, request):
        return request.user.is_superuser

    def set_active(self, request, queryset, active):
        if not self.has_moderate_permission(request):
            raise PermissionDenied()
        with transaction.atomic():
            for store in queryset.select_for_update():
                store.active = active
                store.save(update_fields=["active"])
                audit(request.user, "merch_store_enabled" if active else "merch_store_disabled", store)

    @admin.action(description="Disable selected stores", permissions=["moderate"])
    def disable(self, request, queryset):
        self.set_active(request, queryset, False)

    @admin.action(description="Enable selected stores", permissions=["moderate"])
    def enable(self, request, queryset):
        self.set_active(request, queryset, True)


@admin.register(TaxPolicy)
class TaxPolicyAdmin(ReadOnlyAdmin):
    fields = ("rate", "effective_at", "note")
    list_display = ("rate", "effective_at", "created_by", "created_at")

    def has_add_permission(self, request):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.created_by = request.user
        super().save_model(request, obj, form, change)
        audit(request.user, "merch_tax_change", obj)


def return_action(state):
    @admin.action(description=f"Return: {state}", permissions=["review"])
    def apply(modeladmin, request, queryset):
        if not request.user.is_superuser:
            raise PermissionDenied()
        for entry in queryset:
            try:
                transition_return(request.user, entry.pk, state)
            except ValidationError as exc:
                modeladmin.message_user(request, f"{entry.pk}: {exc.detail}", messages.ERROR)

    apply.__name__ = f"return_{state.lower()}"
    return apply


@admin.register(ReturnRequest)
class ReturnRequestAdmin(ReadOnlyAdmin):
    list_display = ("id", "shipment", "state", "refund_amount", "created_at")
    list_filter = ("state",)
    actions = [return_action(state) for state in ("UNDER_REVIEW", "APPROVED", "REJECTED", "RECEIVED", "REFUNDED")]

    def has_review_permission(self, request):
        return request.user.is_superuser


def shipment_action(state):
    @admin.action(description=f"Move selected shipments to {state}", permissions=["fulfillment"])
    def transition(modeladmin, request, queryset):
        if not modeladmin.has_fulfillment_permission(request):
            raise PermissionDenied()
        for pk in queryset.values_list("pk", flat=True):
            try:
                shipment_transition(request.user, pk, state)
            except ValidationError as exc:
                modeladmin.message_user(request, f"{pk}: {exc.detail}", messages.ERROR)

    transition.__name__ = f"shipment_{state.lower()}"
    return transition


@admin.register(Shipment)
class ShipmentAdmin(ReadOnlyAdmin):
    list_display = ("id", "order", "store", "state", "tracking", "shipped_at", "delivered_at")
    list_filter = ("state", "store")
    actions = [shipment_action(state) for state in ("PROCESSING", "PACKED", "DELIVERED", "RETURNED")]

    def has_fulfillment_permission(self, request):
        return request.user.is_superuser
