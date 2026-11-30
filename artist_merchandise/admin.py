from django import forms
from django.contrib import admin, messages
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.forms import BaseInlineFormSet
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from live_events.admin import ReadOnlyAdmin
from live_events.services import audit

from .models import Category, CommissionPolicy, CustomerAddress, Order, OrderLine, OrderStatusHistory, Product, ProductImage, ReturnRequest, RevenueEntry, Shipment, Store, TaxPolicy, Variant, VariantChange
from .services import available, record_variant, refund, shipment_transition, snapshot_variant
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
                if state in {"APPROVED", "REJECTED"}:
                    from artist_merchandise.notifications import notify
                    notify(product.store.artist, "محصول تأیید شد" if state == "APPROVED" else "محصول رد شد", product.title)

    moderation.__name__ = "set_" + state.lower()
    return moderation


class ArtistStoreChoice(forms.ModelChoiceField):
    def label_from_instance(self, store):
        return f"{store.artist.artistname} — {store.name}"


class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"
        field_classes = {"store": ArtistStoreChoice}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "store" in self.fields:
            self.fields["store"].queryset = Store.objects.select_related("artist").order_by("artist__artistname")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("active") and cleaned.get("state") != Product.State.APPROVED:
            self.add_error("active", "Only approved products can be published.")
        return cleaned


class VariantAdminForm(forms.ModelForm):
    previous_stock = forms.IntegerField(min_value=0, widget=forms.HiddenInput(), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["previous_stock"] = self.instance.stock

    def clean(self):
        cleaned = super().clean()
        if {"selling_price", "cost_price", "artist_estimated_profit"} <= cleaned.keys():
            estimated = cleaned["selling_price"] - cleaned["cost_price"]
            if cleaned["artist_estimated_profit"] != estimated:
                self.add_error("artist_estimated_profit", f"Expected {estimated} (selling price minus cost).")
        if self.instance.pk and "stock" in cleaned:
            stock = cleaned["stock"]
            if cleaned.get("previous_stock") != self.instance.stock:
                self.add_error("stock", "Stock changed since this page was opened. Reload and try again.")
            elif stock != self.instance.stock:
                held = self.instance.stock - available(self.instance, timezone.now())
                if stock < held:
                    self.add_error("stock", "Stock cannot fall below existing reservations.")
        return cleaned


class VariantAdminFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        variants = [form.cleaned_data for form in self.forms if form.cleaned_data]
        if self.instance.state == Product.State.APPROVED and not any(row.get("active") for row in variants):
            raise forms.ValidationError("An approved product needs at least one active SKU.")
        if not variants:
            raise forms.ValidationError("Add at least one SKU.")


class VariantInline(admin.StackedInline):
    model = Variant
    form = VariantAdminForm
    formset = VariantAdminFormSet
    extra = 1
    can_delete = False
    fields = ("sku", "attributes", "original_price", "selling_price", "cost_price",
              "artist_estimated_profit", "calculated_profit", "profit_needs_review", "stock",
              "purchase_limit", "active", "previous_stock")
    readonly_fields = ("calculated_profit", "profit_needs_review")

    @admin.display(description="Calculated estimated profit")
    def calculated_profit(self, variant):
        if variant.selling_price is not None and variant.cost_price is not None:
            return variant.estimated_profit

    @admin.display(description="Negative profit needs review", boolean=True)
    def profit_needs_review(self, variant):
        if variant.selling_price is not None and variant.cost_price is not None:
            return variant.needs_review

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.has_perm("artist_merchandise.change_product")

    def has_add_permission(self, request, obj=None):
        permission = "change_product" if obj and obj.pk else "add_product"
        return request.user.has_perm(f"artist_merchandise.{permission}")

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("artist_merchandise.change_product")


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1

    has_view_permission = VariantInline.has_view_permission
    has_add_permission = VariantInline.has_add_permission
    has_change_permission = VariantInline.has_change_permission
    has_delete_permission = VariantInline.has_change_permission


@admin.register(Product)
class ProductAdmin(ReadOnlyAdmin):
    form = ProductAdminForm
    inlines = (VariantInline, ProductImageInline)
    list_display = ("title", "artist", "state", "active")
    list_filter = ("state", "active", "category", "store__artist")
    search_fields = ("title", "variants__sku", "store__artist__artistname")
    list_select_related = ("store__artist",)
    actions = [
        product_action("APPROVED", True, "Approve and activate selected products"),
        product_action("REJECTED", False, "Reject selected products"),
        product_action("DRAFT", False, "Disable selected products"),
    ]

    @admin.display(ordering="store__artist__artistname")
    def artist(self, product):
        return product.store.artist.artistname

    def has_add_permission(self, request):
        return request.user.has_perm("artist_merchandise.add_product")

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("artist_merchandise.change_product")

    def get_readonly_fields(self, request, obj=None):
        fields = ("store",) if obj else ()
        if not self.has_moderate_permission(request):
            fields += ("state", "active")
        return fields

    def has_moderate_permission(self, request):
        return request.user.is_superuser

    def _changeform_view(self, request, object_id, form_url, extra_context):
        # Django wraps POST in a transaction. Use the same lock order as checkout.
        if request.method == "POST" and object_id and self.has_change_permission(request):
            product = self.get_object(request, unquote(object_id))
            if product:
                list(Variant.objects.select_for_update().filter(product=product).order_by("pk"))
                Product.objects.select_for_update().get(pk=product.pk)
        return super()._changeform_view(request, object_id, form_url, extra_context)

    def save_model(self, request, obj, form, change):
        moderation_reset = change and obj.state == Product.State.APPROVED and not request.user.is_superuser
        if moderation_reset:
            obj.state = Product.State.DRAFT
            obj.active = False
        super().save_model(request, obj, form, change)
        if not change:
            audit(request.user, "merch_admin_product_create", obj)
            audit(request.user, f"merch_admin_product_owner:{obj.store.artist_id}", obj)
        elif form.has_changed():
            audit(request.user, "merch_admin_product_update", obj)
        if moderation_reset or {"state", "active"}.intersection(form.changed_data):
            audit(request.user, f"merch_admin_product_state:{obj.state}:{int(obj.active)}", obj)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        before = {
            variant.pk: snapshot_variant(variant)
            for variant in Variant.objects.filter(pk__in=[obj.pk for obj in instances if obj.pk])
        } if formset.model is Variant else {}
        for obj in formset.deleted_objects:
            audit(request.user, "merch_image_remove", obj)
            obj.delete()
        for obj in instances:
            obj.save()
            if isinstance(obj, Variant):
                record_variant(request.user, obj, before.get(obj.pk, {}), reset_approval=False)
            else:
                audit(request.user, "merch_image_save", obj)
        formset.save_m2m()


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

    def has_add_permission(self, request):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        audit(request.user, "merch_store_create", obj)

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
