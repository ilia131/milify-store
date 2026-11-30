from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from subscriptions.models import Wallet, WalletTransaction

from . import payments, services
from .models import LiveEvent, Ticket, TicketOrder


class Pagination(PageNumberPagination):
    page_size = 20


class EventSerializer(serializers.ModelSerializer):
    artist_uuid = serializers.UUIDField(source="artist.uuid", read_only=True)
    artist_name = serializers.CharField(source="artist.artistname", read_only=True)
    available = serializers.SerializerMethodField()
    sold = serializers.SerializerMethodField()

    def get_available(self, obj):
        return max(0, obj.capacity - services.held(obj, timezone.now()))

    def get_sold(self, obj):
        return obj.orders.filter(state="PAID").aggregate(total=Sum("quantity"))["total"] or 0

    def to_representation(self, instance):
        output = super().to_representation(instance)
        user = self.context["request"].user
        if user.pk != instance.artist.user_id and not user.is_superuser:
            output.pop("entry_url", None)
        return output

    def validate(self, attrs):
        def value(name):
            return attrs.get(name, getattr(self.instance, name, None))

        try:
            ZoneInfo(value("timezone"))
        except (ValueError, ZoneInfoNotFoundError):
            raise ValidationError({"timezone": "Use an IANA timezone."})
        if not value("sales_start") < value("sales_end") <= value("starts_at") < value("ends_at"):
            raise ValidationError("Event and sales times are inconsistent.")
        if value("capacity") < 1 or value("price") < 1:
            raise ValidationError("Capacity and price must be positive.")
        return attrs

    class Meta:
        model = LiveEvent
        exclude = []
        read_only_fields = ["artist", "state"]


class ReservationInput(serializers.Serializer):
    request_key = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=20)


class TopUpInput(serializers.Serializer):
    request_key = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=0, min_value=1)


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ["token", "order", "used_at"]


class OrderSerializer(serializers.ModelSerializer):
    tickets = TicketSerializer(many=True, read_only=True)

    class Meta:
        model = TicketOrder
        fields = ["id", "event", "quantity", "total", "expires_at", "state", "payment", "tickets"]

    def to_representation(self, instance):
        output = super().to_representation(instance)
        if instance.state != "PAID":
            output["tickets"] = []
        if instance.state == "RESERVED" and instance.expires_at <= timezone.now():
            output["state"] = "EXPIRED"
        return output


def validated(cls, request):
    serializer = cls(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class EventViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                   mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = Pagination
    lookup_value_converter = "uuid"

    def get_queryset(self):
        query = LiveEvent.objects.select_related("artist").order_by("starts_at", "pk")
        user = self.request.user
        if user.is_superuser:
            return query
        if user.is_authenticated:
            from django.db.models import Q
            return query.filter(~Q(state__in=["DRAFT", "REJECTED"]) | Q(artist__user=user))
        return query.exclude(state__in=["DRAFT", "REJECTED"])

    def perform_create(self, serializer):
        artist = getattr(self.request.user, "artist_profile", None)
        if artist is None:
            raise PermissionDenied()
        serializer.save(artist=artist)

    @transaction.atomic
    def perform_update(self, serializer):
        event = get_object_or_404(LiveEvent.objects.select_for_update(), pk=serializer.instance.pk)
        if event.artist.user_id != self.request.user.pk and not self.request.user.is_superuser:
            raise PermissionDenied()
        if event.state != "DRAFT":
            raise ValidationError("Only draft events can be edited.")
        serializer.instance = event
        serializer.save()

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def reserve(self, request, pk=None):
        self.get_object()
        data = validated(ReservationInput, request)
        order = services.reserve(request.user, pk, data["request_key"], data["quantity"])
        return Response(OrderSerializer(order).data, status=201)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated], url_path="state")
    def change_state(self, request, pk=None):
        event = services.change_event_state(request.user, pk, request.data.get("state"))
        return Response(self.get_serializer(event).data)


class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = Pagination
    lookup_value_converter = "uuid"

    def get_queryset(self):
        return TicketOrder.objects.filter(user=self.request.user).prefetch_related("tickets").order_by("-created_at", "pk")

    @action(detail=True, methods=["post"], url_path="pay-wallet")
    def pay_wallet(self, request, pk=None):
        return Response(self.get_serializer(services.pay_wallet(request.user, pk)).data)

    @action(detail=True, methods=["post"], url_path="pay-bank")
    def pay_bank(self, request, pk=None):
        payment = payments.prepare_ticket_payment(request.user, pk)
        return Response({"payment_id": payment.pk, "status": payment.status, "checkout": None}, status=202)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return Response(self.get_serializer(services.cancel_order(request.user, pk)).data)

    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        if not request.user.is_superuser:
            raise PermissionDenied()
        return Response(self.get_serializer(services.refund(request.user, pk)).data)

    @action(detail=False, methods=["post"], url_path="redeem/<uuid:token>")
    def redeem(self, request, token=None):
        token = serializers.UUIDField().run_validation(token)
        return Response(TicketSerializer(services.redeem(request.user, token)).data)

    @action(detail=True, methods=["get"], url_path="online-entry")
    def online_entry(self, request, pk=None):
        order = self.get_object()
        event = order.event
        if order.state != "PAID" or not event.online or not event.entry_url or event.state == "CANCELLED":
            raise PermissionDenied()
        if not event.starts_at <= timezone.now() < event.ends_at:
            raise PermissionDenied()
        return Response({"entry_url": event.entry_url})


class LedgerSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ["id", "amount", "transaction_type", "payment", "ticket_order", "merchandise_order", "created_at", "description"]


class WalletViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    pagination_class = Pagination
    serializer_class = LedgerSerializer

    def list(self, request):
        wallet = Wallet.objects.filter(user=request.user).first()
        return Response({"balance": str(wallet.balance if wallet else 0), "currency": "IRT"})

    @action(detail=False)
    def transactions(self, request):
        rows = WalletTransaction.objects.filter(wallet__user=request.user).order_by("-created_at", "pk")
        return self.get_paginated_response(self.get_serializer(self.paginate_queryset(rows), many=True).data)

    @action(detail=False, methods=["post"], url_path="top-up")
    def top_up(self, request):
        data = validated(TopUpInput, request)
        payment = payments.prepare_top_up(request.user, data["amount"], data["request_key"])
        return Response({"payment_id": payment.pk, "status": payment.status, "checkout": None}, status=202)


class RevenueSerializer(serializers.Serializer):
    artist_id = serializers.IntegerField(source="event__artist_id")
    gross = serializers.DecimalField(max_digits=22, decimal_places=0)
    milify = serializers.DecimalField(max_digits=22, decimal_places=0)
    artist_share = serializers.DecimalField(max_digits=22, decimal_places=0)


class RevenueViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = RevenueSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = Pagination

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return TicketOrder.objects.none()
        orders = TicketOrder.objects.filter(state="PAID")
        if not user.is_superuser:
            orders = orders.filter(event__artist__user=user)
        return orders.values("event__artist_id").annotate(
            gross=Sum("total"), milify=Sum("platform_amount"), artist_share=Sum("artist_amount"),
        ).order_by("event__artist_id")
