import uuid

from django.conf import settings
from django.db import models


class Category(models.Model):
    code = models.SlugField(primary_key=True, max_length=40)
    name = models.CharField(max_length=120)
    active = models.BooleanField(default=True)
    position = models.PositiveIntegerField(default=0)


class Store(models.Model):
    artist = models.OneToOneField("artists.Artist", on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="merchandise/stores/", blank=True)
    banner = models.ImageField(upload_to="merchandise/stores/", blank=True)
    active = models.BooleanField(default=True)
    packaging_price = models.PositiveIntegerField(default=0)
    shipping_price = models.PositiveIntegerField(default=0)
    shipping_method = models.CharField(max_length=100, default="Postal delivery")


class Product(models.Model):
    class State(models.TextChoices):
        DRAFT = "DRAFT"
        PENDING = "PENDING"
        ARCHIVED = "ARCHIVED"
        DELETE_REQUESTED = "DELETE_REQ"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"

    store = models.ForeignKey(Store, on_delete=models.PROTECT)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=160)
    description = models.TextField(blank=True)
    specifications = models.JSONField(default=dict, blank=True)
    weight_grams = models.PositiveIntegerField(default=0)
    dimensions_cm = models.JSONField(default=dict, blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)
    active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["store", "slug"], name="merch_store_slug_unique")]


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name="images", on_delete=models.CASCADE)
    image = models.ImageField(upload_to="merchandise/")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]


class Variant(models.Model):
    # A non-variant product has one default SKU with empty attributes.
    product = models.ForeignKey(Product, related_name="variants", on_delete=models.PROTECT)
    sku = models.SlugField(max_length=80, unique=True)
    attributes = models.JSONField(default=dict, blank=True)
    original_price = models.DecimalField(max_digits=10, decimal_places=0)
    selling_price = models.DecimalField(max_digits=10, decimal_places=0)
    cost_price = models.DecimalField(max_digits=10, decimal_places=0)
    artist_estimated_profit = models.DecimalField(max_digits=11, decimal_places=0)
    stock = models.PositiveIntegerField(default=0)
    purchase_limit = models.PositiveSmallIntegerField(default=10)
    active = models.BooleanField(default=True)

    @property
    def estimated_profit(self):
        return self.selling_price - self.cost_price

    @property
    def needs_review(self):
        return self.estimated_profit < 0

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(original_price__gt=0, selling_price__gt=0, cost_price__gte=0,
                                   selling_price__lte=models.F("original_price"), purchase_limit__gt=0),
                name="merch_valid_variant_prices",
            ),
            models.CheckConstraint(
                condition=models.Q(artist_estimated_profit=models.F("selling_price") - models.F("cost_price")),
                name="merch_declared_profit_matches",
            ),
        ]


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    variant = models.ForeignKey(Variant, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "variant"], name="merch_cart_variant_unique")]


class Order(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_key = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    address = models.JSONField()
    invoice = models.JSONField(default=dict, blank=True)
    total = models.DecimalField(max_digits=12, decimal_places=0)
    platform_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, editable=False)
    state = models.CharField(max_length=12, default="RESERVED")
    expires_at = models.DateTimeField()
    payment = models.OneToOneField("subscriptions.Payment", null=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "request_key"], name="merch_order_request_unique")]


class Shipment(models.Model):
    order = models.ForeignKey(Order, related_name="shipments", on_delete=models.PROTECT)
    store = models.ForeignKey(Store, on_delete=models.PROTECT)
    price = models.DecimalField(max_digits=10, decimal_places=0)
    method = models.CharField(max_length=100)
    state = models.CharField(max_length=24, default="PENDING")
    shipping_details = models.JSONField(default=dict, blank=True)
    invoice = models.JSONField(default=dict, blank=True)
    tracking = models.CharField(max_length=120, blank=True)
    shipped_at = models.DateTimeField(null=True)
    delivered_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "store"], name="merch_order_store_unique")]


class OrderLine(models.Model):
    shipment = models.ForeignKey(Shipment, related_name="lines", on_delete=models.PROTECT)
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()
    product_title = models.CharField(max_length=200)
    sku = models.CharField(max_length=80)
    attributes = models.JSONField()
    original_price = models.DecimalField(max_digits=10, decimal_places=0)
    selling_price = models.DecimalField(max_digits=10, decimal_places=0)
    cost_price = models.DecimalField(max_digits=10, decimal_places=0)
    artist_estimated_profit = models.DecimalField(max_digits=11, decimal_places=0)

    class Meta:
        indexes = [models.Index(fields=["variant", "shipment"])]


class CommissionPolicy(models.Model):
    platform_percent = models.DecimalField(max_digits=5, decimal_places=2)
    effective_at = models.DateTimeField(db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="merch_commission_policies")
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(platform_percent__gte=0, platform_percent__lte=100),
                                   name="merch_commission_range"),
        ]


class RevenueEntry(models.Model):
    line = models.ForeignKey(OrderLine, on_delete=models.PROTECT)
    return_request = models.ForeignKey("ReturnRequest", null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12)
    quantity = models.PositiveSmallIntegerField(null=True)
    tax = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    gross = models.DecimalField(max_digits=12, decimal_places=0)
    cost = models.DecimalField(max_digits=12, decimal_places=0)
    provider_fees = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    profit = models.DecimalField(max_digits=12, decimal_places=0)
    platform_percent = models.DecimalField(max_digits=5, decimal_places=2)
    platform_share = models.DecimalField(max_digits=12, decimal_places=0)
    artist_share = models.DecimalField(max_digits=12, decimal_places=0)
    settlement_status = models.CharField(max_length=20, default="UNSETTLED")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["line", "kind"], condition=models.Q(return_request__isnull=True),
                                    name="merch_line_revenue_kind_unique"),
            models.UniqueConstraint(fields=["line", "return_request"], condition=models.Q(return_request__isnull=False),
                                    name="merch_return_line_revenue_unique"),
        ]


class VariantChange(models.Model):
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    before = models.JSONField()
    after = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class CustomerAddress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    details = models.JSONField()
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["user"], condition=models.Q(is_default=True), name="merch_one_default_address",
        )]


class TaxPolicy(models.Model):
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    effective_at = models.DateTimeField(db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(rate__gte=0, rate__lte=100), name="merch_tax_rate_range",
        )]


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, related_name="history", on_delete=models.PROTECT)
    shipment = models.ForeignKey(Shipment, null=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=12)
    previous = models.CharField(max_length=24, blank=True)
    current = models.CharField(max_length=24)
    note = models.CharField(max_length=300, blank=True)
    tracking = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class ReturnRequest(models.Model):
    shipment = models.ForeignKey(Shipment, related_name="return_requests", on_delete=models.PROTECT)
    lines = models.JSONField()
    reason = models.CharField(max_length=240)
    details = models.TextField(blank=True)
    evidence = models.BinaryField(null=True, editable=False)
    restock = models.BooleanField(default=False)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=0, null=True)
    state = models.CharField(max_length=24, default="REQUESTED")
    created_at = models.DateTimeField(auto_now_add=True)


class ArtistBankAccount(models.Model):
    store = models.ForeignKey(Store, on_delete=models.PROTECT)
    encrypted_iban = models.TextField(editable=False)
    last_four = models.CharField(max_length=4, editable=False)
    holder = models.CharField(max_length=160)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ArtistPayout(models.Model):
    class State(models.TextChoices):
        PENDING = "PENDING"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"
        PAID = "PAID"
        CANCELLED = "CANCELLED"

    store = models.ForeignKey(Store, on_delete=models.PROTECT)
    destination = models.ForeignKey(ArtistBankAccount, on_delete=models.PROTECT)
    request_key = models.UUIDField(editable=False)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount = models.DecimalField(max_digits=14, decimal_places=0)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING, db_index=True)
    note = models.CharField(max_length=500, blank=True)
    decision_note = models.CharField(max_length=500, blank=True)
    bank_reference = models.CharField(max_length=100, null=True, blank=True, unique=True)
    paid_at = models.DateTimeField(null=True)
    encrypted_receipt = models.BinaryField(null=True, editable=False)
    history = models.JSONField(default=list, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [("manage_artist_payouts", "Can review and record artist payouts")]
        constraints = [
            models.UniqueConstraint(fields=["store", "request_key"], name="artist_payout_request_unique"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="artist_payout_positive"),
        ]
