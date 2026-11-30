from django.db import IntegrityError, transaction
from django.db.models import Exists, F, Min, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from live_events.services import audit

from . import addresses, returns, services, zibal
from .models import CartItem, Category, CustomerAddress, Order, OrderLine, Product, ProductImage, RevenueEntry, ReturnRequest, Shipment, Store, Variant, VariantChange
from .serializers import (
    CategorySerializer, CheckoutInput, CustomerAddressSerializer, HistorySerializer, ImageSerializer, ItemInput, OrderSerializer, PrivateVariantSerializer,
    ProductCreateSerializer, ProductSerializer, RevenueSerializer, ReturnSerializer, ShipmentSerializer, StoreSerializer,
)


class Pagination(PageNumberPagination):
    page_size = 24


class BaseViewSet(viewsets.GenericViewSet):
    lookup_value_regex = r"[0-9]+"
    pagination_class = Pagination
    permission_classes = [IsAuthenticated]


def checked(serializer, request):
    form = serializer(data=request.data)
    form.is_valid(raise_exception=True)
    return form.validated_data


def catalog():
    return Product.objects.filter(state="APPROVED", active=True, category__active=True, store__active=True, variants__active=True).distinct()


class CatalogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = ProductSerializer
    pagination_class = Pagination

    def get_queryset(self):
        qs = catalog().select_related("store__artist").prefetch_related("images", "variants").order_by("pk")
        for param, field in (("store", "store_id"), ("category", "category_id")):
            value = self.request.query_params.get(param)
            if value:
                if param == "store":
                    value = serializers.IntegerField(min_value=1).run_validation(value)
                qs = qs.filter(**{field: value})
        term = self.request.query_params.get("q", "").strip()[:100]
        if term:
            qs = qs.filter(Q(title__icontains=term) | Q(store__artist__artistname__icontains=term) |
                           Q(category__name__icontains=term))
        if self.request.query_params.get("artist"):
            artist = serializers.IntegerField(min_value=1).run_validation(self.request.query_params["artist"])
            qs = qs.filter(store__artist_id=artist)
        qs = qs.annotate(lowest_price=Min("variants__selling_price", filter=Q(variants__active=True)))
        bounds = {}
        for name in ("min_price", "max_price"):
            value = self.request.query_params.get(name)
            if value:
                field = serializers.DecimalField(max_digits=10, decimal_places=0, min_value=0)
                try:
                    bounds[name] = field.run_validation(value)
                except serializers.ValidationError as exc:
                    raise serializers.ValidationError({name: "قیمت باید عدد صحیح نامنفی و حداکثر ده‌رقمی باشد."}) from exc
        if "min_price" in bounds and "max_price" in bounds and bounds["min_price"] > bounds["max_price"]:
            raise serializers.ValidationError({"max_price": "حداکثر قیمت باید از حداقل کمتر نباشد."})
        for name, lookup in (("min_price", "gte"), ("max_price", "lte")):
            if name in bounds:
                qs = qs.filter(**{f"lowest_price__{lookup}": bounds[name]})
        if self.request.query_params.get("in_stock") == "true":
            held = OrderLine.objects.filter(
                services.held_reservations(timezone.now()),
                variant_id=OuterRef("pk"), shipment__order__state="RESERVED",
            ).values("variant_id").annotate(total=Sum("quantity")).values("total")
            sellable = Variant.objects.filter(product_id=OuterRef("pk"), active=True).annotate(
                held=Coalesce(Subquery(held), 0),
            ).filter(stock__gt=F("held"))
            qs = qs.filter(Exists(sellable))
        ordering = {"price": "lowest_price", "-price": "-lowest_price", "new": "-created_at"}
        qs = qs.order_by(ordering.get(self.request.query_params.get("sort"), "-created_at"), "pk")
        return qs


class CategoriesViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    queryset = Category.objects.filter(active=True).order_by("position", "code")
    serializer_class = CategorySerializer
    pagination_class = Pagination

    def get_queryset(self):
        query = self.queryset
        for key, lookup in (("q", "name__icontains"), ("code", "code")):
            value = self.request.query_params.get(key, "").strip()[:100]
            if value:
                query = query.filter(**{lookup: value})
        return query


class StoreViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.ListModelMixin,
                   mixins.RetrieveModelMixin, BaseViewSet):
    serializer_class = StoreSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        query = Store.objects.select_related("artist").order_by("pk")
        if self.request.user.is_authenticated:
            return query.filter(Q(active=True) | Q(artist__user=self.request.user))
        return query.filter(active=True)

    @action(detail=False, permission_classes=[IsAuthenticated])
    def mine(self, request):
        store = get_object_or_404(Store.objects.select_related("artist"), artist__user=request.user)
        return Response(self.get_serializer(store).data)

    def perform_create(self, serializer):
        artist = getattr(self.request.user, "artist_profile", None)
        if not artist:
            raise PermissionDenied()
        with transaction.atomic():
            from artists.models import Artist
            Artist.objects.select_for_update().get(pk=artist.pk)
            if Store.objects.filter(artist=artist).exists():
                raise serializers.ValidationError("Artist already has a store.")
            audit(self.request.user, "merch_store_create", serializer.save(artist=artist))

    def perform_update(self, serializer):
        if serializer.instance.artist.user_id != self.request.user.pk:
            raise PermissionDenied()
        with transaction.atomic():
            audit(self.request.user, "merch_store_update", serializer.save())


class ManageProductsViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.ListModelMixin,
                            mixins.RetrieveModelMixin, BaseViewSet):
    serializer_class = ProductSerializer

    def get_serializer_class(self):
        return ProductCreateSerializer if self.action == "create" else ProductSerializer

    def get_queryset(self):
        products = Product.objects.filter(store__artist__user=self.request.user).prefetch_related(
            "images", "variants").order_by("pk")
        if self.action == "list":
            query = self.request.query_params
            if query.get("q"):
                products = products.filter(title__icontains=query["q"][:100])
            if query.get("state"):
                products = products.filter(state=query["state"])
        return products

    @transaction.atomic
    def perform_create(self, serializer):
        store = get_object_or_404(Store, artist__user=self.request.user)
        fields = dict(serializer.validated_data)
        initial = fields.pop("initial_variant")
        if Product.objects.filter(store=store, slug=fields["slug"]).exists():
            raise serializers.ValidationError({"slug": "Slug is already in use."})
        try:
            with transaction.atomic():
                product = Product.objects.create(store=store, **fields)
                variant = Variant.objects.create(product=product, **initial)
        except IntegrityError as exc:
            raise serializers.ValidationError("Product slug or SKU conflicts with an existing record.") from exc
        serializer.instance = product
        services.record_variant(self.request.user, variant, {})
        audit(self.request.user, "merch_product_create", product)

    @transaction.atomic
    def perform_update(self, serializer):
        product = Product.objects.select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = product
        try:
            with transaction.atomic():
                product = serializer.save(state="DRAFT")
        except IntegrityError as exc:
            raise serializers.ValidationError({"slug": "Slug conflicts with an existing product."}) from exc
        audit(self.request.user, "merch_product_update", product)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def workflow(self, request, pk=None):
        product = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        operation = serializers.ChoiceField(
            choices=["submit", "publish", "disable", "archive", "request-delete"],
        ).run_validation(request.data.get("operation"))
        if operation == "submit":
            if product.state not in {Product.State.DRAFT, Product.State.REJECTED} or not (
                product.store.active and product.category.active and product.images.exists()
                and product.variants.filter(active=True).exists()
            ):
                raise serializers.ValidationError("محصول شرایط ارسال برای بررسی را ندارد.")
            product.state, product.active = Product.State.PENDING, False
        elif operation == "publish":
            if product.state != Product.State.APPROVED or not (
                product.store.active and product.category.active and product.variants.filter(active=True).exists()
            ):
                raise serializers.ValidationError("انتشار فقط برای محصول تأییدشده مجاز است.")
            product.active = True
        elif operation == "disable":
            product.active = False
        else:
            product.state = Product.State.ARCHIVED if operation == "archive" else Product.State.DELETE_REQUESTED
            product.active = False
        product.save(update_fields=["state", "active", "updated_at"])
        audit(request.user, "merch_product_" + operation, product)
        if operation == "publish":
            from .notifications import notify
            notify(product.store.artist, "محصول منتشر شد", product.title)
        return Response(self.get_serializer(product).data)

    @action(detail=True, methods=["post"], url_path=r"images/(?P<image_id>[0-9]+)/primary")
    @transaction.atomic
    def primary_image(self, request, pk=None, image_id=None):
        product = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        image = get_object_or_404(product.images, pk=image_id)
        ordered = [image, *product.images.exclude(pk=image.pk)]
        for position, item in enumerate(ordered):
            item.position = position
        ProductImage.objects.bulk_update(ordered, ["position"])
        Product.objects.filter(pk=product.pk).update(state=Product.State.DRAFT, active=False)
        audit(request.user, "merch_image_primary", image)
        return Response(status=204)

    @action(detail=True)
    def inventory_history(self, request, pk=None):
        entries = VariantChange.objects.filter(variant__product=self.get_object()).select_related("variant").order_by("-created_at", "-pk")
        page = self.paginate_queryset(entries)
        return self.get_paginated_response([
            {"sku": entry.variant.sku, "before": entry.before.get("stock"), "after": entry.after.get("stock"),
             "created_at": entry.created_at}
            for entry in page
        ])

    @action(detail=True, methods=["get", "post"])
    @transaction.atomic
    def variants(self, request, pk=None):
        product = self.get_object()
        if request.method == "GET":
            entries = product.variants.order_by("pk")
            return self.get_paginated_response(PrivateVariantSerializer(self.paginate_queryset(entries), many=True).data)
        product = Product.objects.select_for_update().get(pk=product.pk)
        form = PrivateVariantSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                variant = form.save(product=product)
        except IntegrityError as exc:
            raise serializers.ValidationError({"sku": "SKU conflicts with an existing record."}) from exc
        services.record_variant(request.user, variant, {})
        return Response(form.data, status=201)

    @action(detail=True, methods=["patch"], url_path=r"variants/(?P<variant_id>[0-9]+)")
    @transaction.atomic
    def variant(self, request, pk=None, variant_id=None):
        product = self.get_object()
        variant = get_object_or_404(Variant.objects.select_for_update(), product=product, pk=variant_id)
        before = services.snapshot_variant(variant)
        form = PrivateVariantSerializer(variant, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        if "stock" in form.validated_data:
            reserved = variant.stock - services.available(variant, timezone.now())
            if form.validated_data["stock"] < reserved:
                raise serializers.ValidationError("Stock cannot fall below existing reservations.")
        try:
            with transaction.atomic():
                variant = form.save()
        except IntegrityError as exc:
            raise serializers.ValidationError({"sku": "SKU conflicts with an existing record."}) from exc
        services.record_variant(request.user, variant, before)
        return Response(form.data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def images(self, request, pk=None):
        product = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        if product.images.count() >= 16:
            raise serializers.ValidationError("حداکثر ۱۶ تصویر مجاز است.")
        form = ImageSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        image = form.save(product=product)
        Product.objects.filter(pk=product.pk).update(state="DRAFT")
        audit(request.user, "merch_image_add", image)
        return Response(form.data, status=201)

    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>[0-9]+)")
    @transaction.atomic
    def remove_image(self, request, pk=None, image_id=None):
        product = self.get_object()
        image = get_object_or_404(ProductImage, product=product, pk=image_id)
        audit(request.user, "merch_image_remove", image)
        image.delete()
        Product.objects.filter(pk=product.pk).update(state="DRAFT")
        return Response(status=204)


class QuoteInput(serializers.Serializer):
    items = ItemInput(many=True, allow_empty=False, max_length=50)


class CartViewSet(BaseViewSet):
    def list(self, request):
        rows = CartItem.objects.filter(user=request.user).select_related("variant__product__store__artist", "variant__product__category").prefetch_related("variant__product__images").order_by("pk")
        def availability(variant):
            product = variant.product
            if not (variant.active and product.active and product.state == "APPROVED" and product.store.active and product.category.active):
                return 0
            return max(0, min(variant.purchase_limit, services.available(variant, timezone.now())))

        data = [{
            "variant": row.variant_id, "quantity": row.quantity,
            "product": row.variant.product_id, "title": row.variant.product.title,
            "slug": row.variant.product.slug, "artist_name": row.variant.product.store.artist.artistname,
            "image": next((request.build_absolute_uri(photo.image.url) for photo in row.variant.product.images.all()), None),
            "sku": row.variant.sku, "attributes": row.variant.attributes, "selling_price": str(row.variant.selling_price),
            "shipping_per_store": row.variant.product.store.shipping_price,
            "available": availability(row.variant),
        } for row in self.paginate_queryset(rows)]
        return self.get_paginated_response(data)

    def create(self, request):
        item = checked(ItemInput, request)
        variant = get_object_or_404(Variant, pk=item["variant"], active=True, product__in=catalog())
        if item["quantity"] > min(variant.purchase_limit, services.available(variant, timezone.now())):
            raise serializers.ValidationError("Insufficient availability.")
        CartItem.objects.update_or_create(user=request.user, variant=variant, defaults={"quantity": item["quantity"]})
        return Response(item)

    @action(detail=False, url_path="checkout-items")
    def checkout_items(self, request):
        items = list(CartItem.objects.filter(user=request.user).order_by("variant_id").values(
            "variant", "quantity",
        )[:51])
        if len(items) > 50:
            raise serializers.ValidationError("Checkout supports up to 50 distinct SKUs.")
        return Response(items)

    @action(detail=False, methods=["post"])
    def quote(self, request):
        return Response(services.quote(checked(QuoteInput, request)["items"]))

    def destroy(self, request, pk=None):
        get_object_or_404(CartItem, user=request.user, variant_id=pk).delete()
        return Response(status=204)


class PayInput(serializers.Serializer):
    method = serializers.ChoiceField(choices=("WALLET", *services.PROVIDERS))


class OrdersViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, BaseViewSet):
    lookup_value_regex = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).select_related("payment").prefetch_related("shipments__lines").order_by("-created_at", "pk")

    def create(self, request):
        data = checked(CheckoutInput, request)
        return Response(self.get_serializer(services.checkout(request.user, key=data.pop("request_key"), **data)).data, status=201)

    @action(detail=False)
    def history(self, request):
        return self.list(request)

    @action(detail=True)
    def invoice(self, request, pk=None):
        order = self.get_object()
        from django.db.models import Sum
        adjustments = ReturnRequest.objects.filter(shipment__order=order, state="REFUNDED").aggregate(amount=Sum("refund_amount"))
        refund_total = order.total if order.state == "REFUNDED" else adjustments["amount"] or 0
        return Response({**(order.invoice or {"total": str(order.total), "legacy": True}),
                         "refund_total": str(refund_total)})

    @action(detail=True)
    def tracking(self, request, pk=None):
        order = self.get_object()
        page = self.paginate_queryset(order.history.exclude(current="ADMIN_NOTE"))
        return self.get_paginated_response(HistorySerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        self.get_object()
        method = checked(PayInput, request)["method"]
        if method == "WALLET":
            return Response(self.get_serializer(services.pay_wallet(request.user, pk)).data)
        if method == zibal.METHOD:
            payment = zibal.start(request.user, pk)
            return Response({"status": payment.status, "checkout": zibal.checkout_url(payment)}, status=202)
        payment = services.prepare_external(request.user, pk, method)
        return Response({"payment_id": payment.pk, "status": payment.status, "checkout": None}, status=202)

    @action(detail=True, methods=["post"], url_path="verify-payment")
    def verify_payment(self, request, pk=None):
        self.get_object()
        return Response(self.get_serializer(zibal.verify(pk, user=request.user)).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        self.get_object()
        return Response(self.get_serializer(services.cancel(request.user, pk)).data)


    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        return Response(self.get_serializer(services.refund(request.user, pk)).data)


class ShippingMetadata(serializers.Serializer):
    carrier = serializers.CharField(max_length=120, required=False)
    weight_grams = serializers.IntegerField(min_value=0, max_value=10000000, required=False)
    packages = serializers.IntegerField(min_value=1, max_value=100, required=False)
    dimensions_cm = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=500),
                                          min_length=3, max_length=3, required=False)
    packaging = serializers.CharField(max_length=100, required=False)
    notes = serializers.CharField(max_length=300, required=False)
    estimated_delivery = serializers.DateField(required=False)

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if "estimated_delivery" in value:
            value["estimated_delivery"] = value["estimated_delivery"].isoformat()
        return value


class ShipmentInput(serializers.Serializer):
    state = serializers.ChoiceField(choices=["PROCESSING", "PACKED", "PACKING", "READY_TO_SHIP", "SHIPPED",
        "IN_TRANSIT", "OUT_FOR_DELIVERY", "DELIVERY_FAILED", "DELIVERED", "RETURN_REQUESTED", "RETURNED"])
    tracking = serializers.CharField(max_length=120, allow_blank=True, default="")
    metadata = ShippingMetadata(required=False)


class AddressViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = CustomerAddressSerializer
    pagination_class = Pagination
    lookup_value_regex = r"[0-9]+"

    def get_queryset(self):
        return CustomerAddress.objects.filter(user=self.request.user).order_by("-is_default", "pk")

    def perform_create(self, serializer):
        serializer.instance = addresses.save_address(self.request.user, serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = addresses.save_address(self.request.user, serializer.validated_data, serializer.instance.pk)

    def perform_destroy(self, instance):
        addresses.delete_address(self.request.user, instance.pk)

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        instance = addresses.save_address(request.user, {"is_default": True}, pk)
        return Response(self.get_serializer(instance).data)


class ShippingViewSet(mixins.ListModelMixin, BaseViewSet):
    serializer_class = ShipmentSerializer

    def get_queryset(self):
        query = Shipment.objects.filter(order__state__in=["PAID", "REFUNDED"]).select_related("order").prefetch_related("lines")
        if self.request.user.is_superuser:
            return query.order_by("-pk")
        return query.filter(store__artist__user=self.request.user).order_by("-pk")

    @action(detail=True)
    def destination(self, request, pk=None):
        shipment = self.get_object()
        if not request.user.is_superuser and shipment.state not in {"PAID", "PROCESSING", "PACKED", "PACKING", "READY_TO_SHIP", "SHIPPED"}:
            raise PermissionDenied()
        audit(request.user, "merch_destination_read", shipment)
        return Response(shipment.order.address, headers={"Cache-Control": "private, no-store"})

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        # Buyer may request their own return; the service authorizes other operations to the seller.
        data = checked(ShipmentInput, request)
        shipment = services.shipment_transition(request.user, pk, **data)
        return Response(self.get_serializer(shipment).data)


class ReturnItem(serializers.Serializer):
    line = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class ReturnInput(serializers.Serializer):
    shipment_id = serializers.IntegerField(min_value=1)
    lines = ReturnItem(many=True, allow_empty=False, max_length=50)
    reason = serializers.CharField(max_length=240)
    details = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    evidence = serializers.ImageField(required=False)

    def validate_evidence(self, file):
        if file.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Evidence cannot exceed 5 MiB.")
        return file


class ReturnTransition(serializers.Serializer):
    state = serializers.ChoiceField(choices=["UNDER_REVIEW", "APPROVED", "REJECTED",
        "RETURN_IN_TRANSIT", "RECEIVED", "REFUNDED", "CANCELLED"])
    restock = serializers.BooleanField(default=False)


class ReturnViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, BaseViewSet):
    serializer_class = ReturnSerializer

    def get_queryset(self):
        from django.db.models import Q
        query = ReturnRequest.objects.select_related("shipment").defer("evidence").order_by("-pk")
        user = self.request.user
        if not user.is_superuser:
            query = query.filter(Q(shipment__order__user=user) | Q(shipment__store__artist__user=user))
        return query

    def create(self, request):
        data = checked(ReturnInput, request)
        if "evidence" in data:
            data["evidence"] = data["evidence"].read()
        result = returns.request_return(request.user, **data)
        return Response(self.get_serializer(result).data, status=201)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        self.get_object()
        result = returns.transition(request.user, pk, **checked(ReturnTransition, request))
        return Response(self.get_serializer(result).data)

    @action(detail=True)
    def evidence(self, request, pk=None):
        from django.http import HttpResponse
        entry = self.get_object()
        if not entry.evidence:
            return Response(status=404)
        audit(request.user, "merch_return_evidence_read", entry)
        return HttpResponse(bytes(entry.evidence), content_type="application/octet-stream", headers={
            "Content-Disposition": 'attachment; filename="return-evidence"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        })


class RevenueViewSet(mixins.ListModelMixin, BaseViewSet):
    serializer_class = RevenueSerializer

    def get_queryset(self):
        rows = RevenueEntry.objects.select_related("line__shipment").order_by("-pk")
        if not self.request.user.is_superuser:
            rows = rows.filter(line__shipment__store__artist__user=self.request.user)
        return rows


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def callback(request):
    return Response({"code": "provider_deferred"}, status=503)


class ZibalCallbackThrottle(AnonRateThrottle):
    rate = "120/minute"
    scope = "merch_zibal_callback"


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ZibalCallbackThrottle])
def zibal_callback(request):
    authority = request.query_params.get("trackId", "")
    # Known local orders can be displayed as processing even if Verify is unavailable.
    try:
        order_id = zibal.check_callback(authority)
    except zibal.GatewayUnavailable:
        order_id = Order.objects.filter(payment__purpose=zibal.PURPOSE, payment__authority=authority).values_list("pk", flat=True).first()
    return Response({"order": str(order_id)} if order_id else {"order": None}, status=200 if order_id else 404)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def providers(request):
    methods = {"WALLET": "ACTIVE", **dict.fromkeys(services.PROVIDERS, "DEFERRED")}
    if zibal.enabled():
        methods[zibal.METHOD] = "ACTIVE"
    return Response(methods)
