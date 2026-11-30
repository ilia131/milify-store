from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from artist_merchandise import models as m
from artist_merchandise.serializers import OrderSerializer, PrivateVariantSerializer
from artists.models import Artist
from seo.models import SEOPage
from subscriptions.models import Payment

from .access import capabilities

User = get_user_model()


class Customer(serializers.ModelSerializer):
    phone = serializers.CharField(source="verifiedmobile.number", read_only=True, default=None)
    password = serializers.CharField(write_only=True, required=False, max_length=128, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "is_active", "created_at", "phone", "password")
        read_only_fields = ("created_at",)

    def validate(self, data):
        if self.instance and (self.instance.is_staff or self.instance.is_superuser):
            raise serializers.ValidationError("Staff accounts are managed separately.")
        if self.instance and "password" in data:
            raise serializers.ValidationError("Use account password recovery.")
        if not self.instance:
            if "password" not in data:
                raise serializers.ValidationError({"password": "An initial password is required."})
            validate_password(data["password"], User(**{k: v for k, v in data.items() if k != "password"}))
        return data

    def create(self, data):
        return User.objects.create_user(**data)


class ArtistProfile(serializers.ModelSerializer):
    store_id = serializers.IntegerField(source="store.pk", read_only=True, default=None)

    class Meta:
        model = Artist
        fields = ("id", "user", "artistname", "bio", "profile_pic", "background", "youtube_embed", "store_id", "created_at")
        extra_kwargs = {"artistname": {"required": True, "allow_null": False, "allow_blank": False}}

    def validate_user(self, user):
        if self.instance and self.instance.user_id != user.pk:
            raise serializers.ValidationError("Artist ownership cannot be reassigned.")
        if not user.is_active:
            raise serializers.ValidationError("Choose an active account.")
        return user

    @transaction.atomic
    def create(self, data):
        artist = super().create(data)
        User.objects.filter(pk=artist.user_id).update(is_artist=True)
        return artist


class Seller(serializers.ModelSerializer):
    class Meta:
        model = m.Store
        fields = ("id", "artist", "name", "description", "logo", "banner", "active", "packaging_price", "shipping_price", "shipping_method")

    def validate_artist(self, artist):
        if self.instance and self.instance.artist_id != artist.pk:
            raise serializers.ValidationError("Store ownership cannot be reassigned.")
        return artist


class Category(serializers.ModelSerializer):
    class Meta:
        model = m.Category
        fields = ("code", "name", "active", "position")


class Product(serializers.ModelSerializer):
    artist = serializers.CharField(source="store.artist.artistname", read_only=True)

    class Meta:
        model = m.Product
        fields = ("id", "store", "artist", "category", "title", "slug", "description", "specifications",
                  "weight_grams", "dimensions_cm", "active", "state", "created_at", "updated_at")
        read_only_fields = ("active", "state")

    def validate_category(self, category):
        if not category.active:
            raise serializers.ValidationError("دسته‌بندی غیرفعال است.")
        return category

    def validate(self, data):
        if self.instance and data.get("store", self.instance.store).pk != self.instance.store_id:
            raise serializers.ValidationError({"store": "Product ownership cannot be reassigned."})
        return data


class Variant(PrivateVariantSerializer):
    class Meta(PrivateVariantSerializer.Meta):
        fields = [*PrivateVariantSerializer.Meta.fields, "product"]

    def validate_product(self, product):
        if self.instance and self.instance.product_id != product.pk:
            raise serializers.ValidationError("Variant ownership cannot be reassigned.")
        return product


class Image(serializers.ModelSerializer):
    class Meta:
        model = m.ProductImage
        fields = ("id", "product", "image", "position")

    def validate_image(self, image):
        if image.size > 8 * 1024 * 1024 or getattr(image.image, "format", None) not in {"JPEG", "PNG", "WEBP"}:
            raise serializers.ValidationError("Upload a JPEG, PNG or WebP image under 8 MB.")
        return image

    def validate_product(self, product):
        if self.instance and self.instance.product_id != product.pk:
            raise serializers.ValidationError("Image ownership cannot be reassigned.")
        return product


class Order(OrderSerializer):
    customer = serializers.SerializerMethodField()
    item_count = serializers.IntegerField(read_only=True)

    def get_fields(self):
        fields = super().get_fields()
        if self.context.get("view") and self.context["view"].action == "list":
            for name in ("shipments", "invoice", "address"):
                fields.pop(name, None)
        return fields

    def get_customer(self, order):
        data = {"id": order.user_id, "name": " ".join(filter(None, (order.user.first_name, order.user.last_name))) or order.user.username}
        if "private" in capabilities(self.context["request"].user):
            data.update(email=order.user.email, created_at=order.user.created_at)
        return data

    def to_representation(self, order):
        data = super().to_representation(order)
        rights = capabilities(self.context["request"].user)
        if not {"private", "delivery"} & rights or self.context["view"].action != "retrieve":
            data.pop("address", None)
        if "finance" not in rights:
            data.pop("payment_reference", None)
        if not {"private", "delivery"} & rights:
            for shipment in data.get("shipments", []):
                shipment.pop("shipping_details", None)
        if order.payment_id:
            data["payment_method"] = order.payment.purpose
        return data

    class Meta(OrderSerializer.Meta):
        fields = [*OrderSerializer.Meta.fields, "customer", "item_count"]


class PaymentRecord(serializers.ModelSerializer):
    order = serializers.UUIDField(source="order.pk", read_only=True)

    class Meta:
        model = Payment
        fields = ("id", "order", "amount", "purpose", "status", "ref_id", "created_at", "paid_at")


class Revenue(serializers.ModelSerializer):
    order = serializers.UUIDField(source="line.shipment.order_id", read_only=True)
    artist = serializers.CharField(source="line.shipment.store.artist.artistname", read_only=True)

    class Meta:
        model = m.RevenueEntry
        fields = ("id", "order", "artist", "kind", "gross", "platform_share", "artist_share", "settlement_status", "created_at")


class Shipment(serializers.ModelSerializer):
    class Meta:
        model = m.Shipment
        fields = ("id", "order", "store", "state", "method", "price", "tracking", "shipped_at", "delivered_at")


class Return(serializers.ModelSerializer):
    order = serializers.UUIDField(source="shipment.order_id", read_only=True)

    class Meta:
        model = m.ReturnRequest
        fields = ("id", "order", "shipment", "lines", "reason", "details", "state", "refund_amount", "created_at")


class Commission(serializers.ModelSerializer):
    platform_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)

    class Meta:
        model = m.CommissionPolicy
        fields = ("id", "platform_percent", "effective_at", "description", "created_at")


class Tax(serializers.ModelSerializer):
    rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)

    class Meta:
        model = m.TaxPolicy
        fields = ("id", "rate", "effective_at", "note", "created_at")


class StoreSEO(serializers.ModelSerializer):
    page_type = serializers.ChoiceField(choices=["STORE_PRODUCT", "STORE_CATEGORY", "STORE_ARTIST"])
    object_id = serializers.CharField(max_length=40)

    class Meta:
        model = SEOPage
        fields = ("id", "page_type", "object_id", "slug", "title", "description", "canonical_url",
                  "robots", "is_indexable", "is_active")

    def validate(self, data):
        kind = data.get("page_type", getattr(self.instance, "page_type", None))
        key = data.get("object_id", getattr(self.instance, "object_id", None))
        model = {"STORE_PRODUCT": m.Product, "STORE_CATEGORY": m.Category, "STORE_ARTIST": m.Store}[kind]
        if not key or (model is not m.Category and (not key.isascii() or not key.isdecimal() or len(key) > 18)):
            raise serializers.ValidationError({"object_id": "Invalid object identifier."})
        if not model.objects.filter(pk=key).exists():
            raise serializers.ValidationError({"object_id": "Choose an existing store object."})
        canonical = data.get("canonical_url")
        if canonical:
            parsed = urlsplit(canonical)
            if parsed.scheme != "https" or parsed.netloc != "store.milify.ir" or parsed.query or parsed.fragment:
                raise serializers.ValidationError({"canonical_url": "Use a store.milify.ir HTTPS URL."})
        return data
