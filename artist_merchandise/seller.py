from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Product, RevenueEntry, Shipment, Store, Variant
from .services import commission_percent
from .serializers import ShipmentSerializer
from django.utils import timezone


class ReportFilters(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    product = serializers.IntegerField(min_value=1, required=False)
    category = serializers.SlugField(max_length=40, required=False)
    state = serializers.CharField(max_length=24, required=False)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_report(request):
    store = get_object_or_404(Store, artist__user=request.user)
    filters = ReportFilters(data=request.query_params)
    filters.is_valid(raise_exception=True)
    values = filters.validated_data
    if values.get("start") and values.get("end") and values["start"] > values["end"]:
        raise serializers.ValidationError({"end": "پایان بازه باید پس از شروع آن باشد."})
    rows = RevenueEntry.objects.filter(line__shipment__store=store)
    for field, lookup in [
        ("start", "created_at__date__gte"), ("end", "created_at__date__lte"),
        ("product", "line__variant__product_id"), ("category", "line__variant__product__category_id"),
        ("state", "line__shipment__state"),
    ]:
        if field in values:
            rows = rows.filter(**{lookup: values[field]})
    totals = rows.aggregate(**{field: Sum(field, default=0) for field in
        ("gross", "cost", "profit", "artist_share", "platform_share")},
        orders=Count("line__shipment_id", distinct=True, filter=Q(kind="SALE")))
    money = {field: str(value) for field, value in totals.items() if field != "orders"}
    products = Product.objects.filter(store=store)
    sales = rows.filter(kind="SALE")
    def series(trunc):
        return [{**entry, "gross": str(entry["gross"])} for entry in
                rows.annotate(period=trunc("created_at")).values("period").annotate(
                    gross=Sum("gross"), orders=Count("line__shipment_id", distinct=True, filter=Q(kind="SALE")),
                ).order_by("-period")[:90]]
    recent = Shipment.objects.filter(store=store, order__state__in=["PAID", "REFUNDED"]).prefetch_related("lines").order_by("-pk")[:5]
    return Response({
        "products": products.count(),
        "states": list(products.values("state").annotate(count=Count("pk")).order_by("state")),
        "published": products.filter(state="APPROVED", active=True).count(),
        "out_of_stock": products.filter(~Exists(Variant.objects.filter(product_id=OuterRef("pk"), active=True, stock__gt=0))).count(),
        "totals": {**money, "orders": totals["orders"]},
        "settlement": [{"status": row["settlement_status"], "amount": str(row["amount"])}
            for row in rows.values("settlement_status").annotate(amount=Sum("artist_share")).order_by("settlement_status")],
        "commission_percent": str(commission_percent(timezone.now())),
        "daily": series(TruncDay),
        "monthly": series(TruncMonth),
        "top_products": list(sales.values("line__product_title").annotate(quantity=Sum("quantity")).order_by("-quantity")[:10]),
        "recent_orders": ShipmentSerializer(recent, many=True).data,
    })


class SellerShipmentSerializer(ShipmentSerializer):
    date = serializers.DateTimeField(source="order.created_at", read_only=True)
    payment_state = serializers.CharField(source="order.state", read_only=True)
    reference = serializers.SerializerMethodField()

    def get_reference(self, shipment):
        return shipment.order_id.hex[:12].upper()

    class Meta(ShipmentSerializer.Meta):
        fields = [*ShipmentSerializer.Meta.fields, "date", "payment_state", "reference"]


def seller_shipments(request):
    return Shipment.objects.filter(store__artist__user=request.user).select_related("order", "store").prefetch_related("lines")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_orders(request):
    from .views import Pagination

    shipments = seller_shipments(request).order_by("-order__created_at", "-pk")
    filters = ReportFilters(data=request.query_params)
    filters.is_valid(raise_exception=True)
    for key, lookup in (("product", "lines__variant__product_id"), ("category", "lines__variant__product__category_id"),
                        ("state", "state")):
        if key in filters.validated_data:
            shipments = shipments.filter(**{lookup: filters.validated_data[key]})
    pager = Pagination()
    page = pager.paginate_queryset(shipments.distinct(), request)
    return pager.get_paginated_response(SellerShipmentSerializer(page, many=True).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def seller_order(request, pk):
    from .models import OrderStatusHistory, ReturnRequest
    from .serializers import HistorySerializer
    from .services import shipment_transition
    from .views import ShipmentInput, checked

    shipment = get_object_or_404(seller_shipments(request), pk=pk)
    allowed = {
        "PAID": ["PROCESSING"], "PROCESSING": ["PACKED"], "PACKED": ["READY_TO_SHIP", "SHIPPED"],
        "PACKING": ["READY_TO_SHIP"], "READY_TO_SHIP": ["SHIPPED"],
        "SHIPPED": ["IN_TRANSIT", "DELIVERED", "DELIVERY_FAILED"],
        "IN_TRANSIT": ["OUT_FOR_DELIVERY", "DELIVERED", "DELIVERY_FAILED"],
        "OUT_FOR_DELIVERY": ["DELIVERED", "DELIVERY_FAILED"], "DELIVERY_FAILED": ["OUT_FOR_DELIVERY"],
    }
    transitions = allowed.get(shipment.state, []) if shipment.order.state == "PAID" else []
    if request.method == "POST":
        data = checked(ShipmentInput, request)
        if data["state"] not in transitions:
            raise serializers.ValidationError("تغییر وضعیت مجاز نیست.")
        shipment_transition(request.user, pk, **data)
        shipment.refresh_from_db()
        transitions = allowed.get(shipment.state, [])
    return Response({
        **SellerShipmentSerializer(shipment).data,
        "transitions": transitions,
        "history": HistorySerializer(OrderStatusHistory.objects.filter(shipment=shipment).order_by("-created_at")[:100], many=True).data,
        "returns": list(ReturnRequest.objects.filter(shipment=shipment).order_by("-created_at").values("state", "created_at")[:50]),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_notifications(request):
    from accounts.models import UserNotification
    from accounts.notifications.serializers import UserNotificationSerializer
    from .views import Pagination

    rows = UserNotification.objects.filter(user=request.user, notification_type="artist_store")
    pager = Pagination()
    return pager.get_paginated_response(UserNotificationSerializer(pager.paginate_queryset(rows, request), many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_identity(request):
    artist = getattr(request.user, "artist_profile", None)
    if not artist:
        raise PermissionDenied("این حساب به هنرمند متصل نیست.")
    return Response({"name": artist.artistname})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_revenue(request):
    from .serializers import RevenueSerializer
    from .views import Pagination

    store = get_object_or_404(Store, artist__user=request.user)
    rows = RevenueEntry.objects.filter(line__shipment__store=store).select_related("line__shipment").order_by("-pk")
    pager = Pagination()
    return pager.get_paginated_response(RevenueSerializer(pager.paginate_queryset(rows, request), many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def seller_destination(request, pk):
    from live_events.services import audit

    shipment = get_object_or_404(seller_shipments(request), pk=pk)
    if shipment.order.state != "PAID" or shipment.state not in {"PAID", "PROCESSING", "PACKED", "PACKING", "READY_TO_SHIP", "SHIPPED"}:
        raise PermissionDenied("نشانی فقط هنگام آماده‌سازی و ارسال در دسترس است.")
    audit(request.user, "merch_destination_read", shipment)
    keys = ("recipient", "phone", "province", "city", "address", "postal_code")
    return Response({key: shipment.order.address.get(key) for key in keys}, headers={"Cache-Control": "private, no-store"})
