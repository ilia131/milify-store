import re
import unicodedata
from decimal import Decimal, ROUND_DOWN

from django.utils import timezone

from rest_framework import serializers

from .models import Category, CustomerAddress, Order, OrderLine, OrderStatusHistory, Product, ProductImage, RevenueEntry, Shipment, Store, Variant, ReturnRequest


def validate_merch_image(file):
    if file.size > 8 * 1024 * 1024:
        raise serializers.ValidationError("حداکثر حجم تصویر ۸ مگابایت است.")
    image = file.image
    if image.format not in {"JPEG", "PNG", "WEBP"} or max(image.size) > 4096:
        raise serializers.ValidationError("تصویر JPEG، PNG یا WebP با حداکثر ابعاد ۴۰۹۶ پیکسل لازم است.")
    return file


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["code", "name"]


class StoreSerializer(serializers.ModelSerializer):
    validate_logo = staticmethod(validate_merch_image)
    validate_banner = staticmethod(validate_merch_image)

    artist_name = serializers.CharField(source="artist.artistname", read_only=True)
    artist_uuid = serializers.UUIDField(source="artist.uuid", read_only=True)
    artist_bio = serializers.CharField(source="artist.bio", read_only=True)
    artist_image = serializers.ImageField(source="artist.profile_pic", read_only=True)
    class Meta:
        model = Store
        fields = ["id", "artist", "artist_name", "artist_uuid", "artist_bio", "artist_image", "name", "description", "logo", "banner", "active", "shipping_price", "shipping_method", "packaging_price"]
        read_only_fields = ["artist", "active"]


class PublicVariantSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()

    def get_available(self, obj):
        from .services import available
        return max(0, available(obj, timezone.now()))
    class Meta:
        model = Variant
        fields = ["id", "sku", "attributes", "original_price", "selling_price", "purchase_limit", "active", "available"]


class PrivateVariantSerializer(PublicVariantSerializer):
    estimated_profit = serializers.DecimalField(max_digits=11, decimal_places=0, read_only=True)
    needs_review = serializers.BooleanField(read_only=True)
    estimated_margin_percent = serializers.SerializerMethodField()

    def get_estimated_margin_percent(self, obj):
        return str((100 * obj.estimated_profit / obj.selling_price).quantize(Decimal("0.01")))

    def validate(self, attrs):
        prices = ("original_price", "selling_price", "cost_price", "artist_estimated_profit")
        if self.instance and any(f in attrs for f in prices) and not all(f in attrs for f in prices):
            raise serializers.ValidationError("Pass all four financial fields when changing price or cost.")
        def value(name):
            return attrs.get(name, getattr(self.instance, name, None))
        original, selling, cost, declared = map(value, prices)
        if min(original, selling) <= 0 or selling > original or cost < 0:
            raise serializers.ValidationError("Invalid original, selling or cost price.")
        calculated = selling - cost
        if calculated != declared:
            raise serializers.ValidationError({"artist_estimated_profit": f"Expected {calculated}."})
        if value("purchase_limit") is not None and value("purchase_limit") < 1:
            raise serializers.ValidationError("Purchase limit must be positive.")
        return attrs

    class Meta:
        model = Variant
        fields = [*PublicVariantSerializer.Meta.fields, "cost_price", "artist_estimated_profit", "stock",
                  "estimated_profit", "estimated_margin_percent", "needs_review"]


class ImageSerializer(serializers.ModelSerializer):
    validate_image = staticmethod(validate_merch_image)

    class Meta:
        model = ProductImage
        fields = ["id", "image", "position"]


class ProductSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="store.artist.artistname", read_only=True)
    images = ImageSerializer(many=True, read_only=True)
    variants = serializers.SerializerMethodField()

    def validate_category(self, category):
        if not category.active:
            raise serializers.ValidationError("دسته‌بندی غیرفعال است.")
        return category

    def get_variants(self, obj):
        return PublicVariantSerializer([variant for variant in obj.variants.all() if variant.active], many=True).data

    class Meta:
        model = Product
        fields = ["id", "store", "artist_name", "category", "title", "slug", "description", "specifications", "weight_grams",
                  "dimensions_cm", "state", "active", "images", "variants", "created_at", "updated_at"]
        read_only_fields = ["store", "state"]


class ProductCreateSerializer(ProductSerializer):
    initial_variant = PrivateVariantSerializer(write_only=True)

    class Meta(ProductSerializer.Meta):
        fields = [*ProductSerializer.Meta.fields, "initial_variant"]

class ItemInput(serializers.Serializer):
    variant = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class AddressInput(serializers.Serializer):
    recipient = serializers.CharField(max_length=150)
    phone = serializers.RegexField(r"^\+?[0-9]{8,15}$")
    province = serializers.CharField(max_length=80)
    city = serializers.CharField(max_length=80)
    address = serializers.CharField(max_length=500)
    postal_code = serializers.RegexField(r"^[0-9]{10}$")


def ascii_digits(value):
    return "".join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in value)


class DetailedAddressInput(serializers.Serializer):
    recipient = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=40)
    alternate_phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    country = serializers.ChoiceField(choices=["IR"], default="IR")
    province = serializers.CharField(max_length=80)
    city = serializers.CharField(max_length=80)
    district = serializers.CharField(max_length=80, required=False, allow_blank=True)
    neighborhood = serializers.CharField(max_length=80, required=False, allow_blank=True)
    postal_code = serializers.CharField(max_length=10)
    street = serializers.CharField(max_length=160)
    alley = serializers.CharField(max_length=120, required=False, allow_blank=True)
    number = serializers.CharField(max_length=20)
    unit = serializers.CharField(max_length=20, required=False, allow_blank=True)
    floor = serializers.CharField(max_length=20, required=False, allow_blank=True)
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)
    landmark = serializers.CharField(max_length=200, required=False, allow_blank=True)
    delivery_notes = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_phone(self, value):
        from mobile_auth.service import normalize_mobile
        try:
            number = normalize_mobile(value)
            if not number.startswith("+98"):
                raise ValueError()
            return number
        except ValueError as exc:
            raise serializers.ValidationError("شماره موبایل ایران را وارد کنید.") from exc

    def validate_postal_code(self, value):
        normalized = ascii_digits(value)
        if not re.fullmatch(r"[0-9]{10}", normalized):
            raise serializers.ValidationError("کد پستی باید ۱۰ رقم باشد.")
        return normalized

    def validate_alternate_phone(self, value):
        value = re.sub(r"[ ()-]", "", ascii_digits(value))
        if value and not re.fullmatch(r"(?:0|\+98)[0-9]{10}", value):
            raise serializers.ValidationError("شماره تماس ایران را وارد کنید.")
        return value


class CustomerAddressSerializer(serializers.ModelSerializer):
    details = DetailedAddressInput()

    class Meta:
        model = CustomerAddress
        fields = ["id", "details", "is_default"]

    def validate_details(self, value):
        if self.instance:
            serializer = DetailedAddressInput(data={**self.instance.details, **value})
            serializer.is_valid(raise_exception=True)
            return serializer.validated_data
        return value


class CheckoutInput(serializers.Serializer):
    request_key = serializers.UUIDField()
    items = ItemInput(many=True, allow_empty=False, max_length=50)
    address = serializers.DictField(required=False)
    address_id = serializers.IntegerField(min_value=1, required=False)
    save_address = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if ("address_id" in attrs) == ("address" in attrs):
            raise serializers.ValidationError("Select a saved address or provide one new address.")
        if attrs["save_address"] and "address" not in attrs:
            raise serializers.ValidationError("Only a new address may be saved.")
        if "address" in attrs:
            value = attrs["address"]
            # Keep the Phase 3 legacy checkout contract for existing clients.
            cls = DetailedAddressInput if attrs["save_address"] or {"country", "street", "number"} & value.keys() else AddressInput
            form = cls(data=value)
            form.is_valid(raise_exception=True)
            attrs["address"] = dict(form.validated_data)
        return attrs


class HistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["shipment", "actor_role", "previous", "current", "note", "tracking", "created_at"]


class ReturnSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnRequest
        fields = ["id", "shipment", "lines", "reason", "details", "state", "refund_amount", "created_at"]


class BuyerLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderLine
        fields = ["id", "product_title", "sku", "attributes", "quantity", "original_price", "selling_price"]


class ShipmentSerializer(serializers.ModelSerializer):
    lines = BuyerLineSerializer(many=True, read_only=True)

    class Meta:
        model = Shipment
        fields = ["id", "store", "price", "method", "state", "tracking", "shipped_at", "delivered_at", "shipping_details", "invoice", "lines"]


class OrderSerializer(serializers.ModelSerializer):
    shipments = ShipmentSerializer(many=True, read_only=True)

    payment_status = serializers.SerializerMethodField()
    payment_reference = serializers.SerializerMethodField()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if (instance.state == "RESERVED" and instance.expires_at <= timezone.now()
                and data["payment_status"] != "PROCESSING"):
            data["state"] = "EXPIRED"
        return data

    def get_payment_status(self, instance):
        if instance.payment_id:
            payment = instance.payment
            if payment.status == "SUCCESS":
                return "PAID"
            if payment.purpose == "MERCH_ZIBAL" and payment.status == "PENDING":
                return "PROCESSING"
            if payment.status != "PENDING":
                return payment.status
        if instance.state in ("CANCELLED", "FAILED"):
            return instance.state
        return "EXPIRED" if instance.expires_at <= timezone.now() else "PENDING"

    def get_payment_reference(self, instance):
        if instance.payment_id and instance.payment.purpose == "MERCH_ZIBAL" and instance.payment.status == "SUCCESS":
            return instance.payment.ref_id
        return None

    class Meta:
        model = Order
        fields = ["id", "address", "total", "invoice", "state", "created_at", "expires_at",
                  "payment", "payment_status", "payment_reference", "shipments"]


class RevenueSerializer(serializers.ModelSerializer):
    snapshot = serializers.SerializerMethodField()

    def get_snapshot(self, entry):
        line = entry.line
        sign = -1 if entry.kind == "REFUND" else 1
        quantity = entry.quantity or line.quantity
        estimate = line.artist_estimated_profit * quantity
        estimated_platform = (max(estimate, Decimal(0)) * entry.platform_percent / 100).quantize(Decimal(1), rounding=ROUND_DOWN)
        return {
            "sku": line.sku,
            "estimated_platform_share": str(sign * estimated_platform),
            "estimated_artist_share": str(sign * (estimate - estimated_platform)),
            "profit_variance": str(entry.profit - sign * estimate),
            "original_unit_price": str(line.original_price),
            "selling_unit_price": str(line.selling_price),
            "discount": str(sign * (line.original_price-line.selling_price) * quantity),
            "estimated_profit": str(sign * line.artist_estimated_profit * quantity),
            "system_estimated_profit": str(sign * (line.selling_price-line.cost_price) * quantity),
            "shipping_charge_for_shipment": str(line.shipment.price),
            "packaging_charge_for_shipment": line.shipment.invoice.get("packaging", "0"),
            "refund_product_amount": str(-entry.gross if sign == -1 else 0),
        }

    class Meta:
        model = RevenueEntry
        fields = ["id", "line", "kind", "quantity", "gross", "cost", "tax", "provider_fees", "profit", "platform_percent",
                  "platform_share", "artist_share", "settlement_status", "snapshot", "created_at"]
