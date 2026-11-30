from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import filters, mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from artist_merchandise import models as m, returns, services
from artist_merchandise.serializers import HistorySerializer
from artist_merchandise.views import ShipmentInput
from artists.models import Artist
from live_events.services import audit
from seo.models import SEOPage
from subscriptions.models import Payment

from . import serializers as s
from .access import AdminLoginSerializer, AdminRefreshSerializer, StoreAdminJWT, capabilities

User = get_user_model()


class LoginThrottle(AnonRateThrottle):
    scope = "store_admin_login"
    rate = "8/minute"


class Login(TokenObtainPairView):
    serializer_class = AdminLoginSerializer
    throttle_classes = [LoginThrottle]


class Refresh(TokenRefreshView):
    serializer_class = AdminRefreshSerializer


class Allowed(BasePermission):
    def has_permission(self, request, view):
        rights = capabilities(request.user)
        capability = getattr(view, "action_capability", {}).get(getattr(view, "action", ""), view.capability)
        return bool(rights) and (capability is None or capability in rights)


class AdminView(APIView):
    authentication_classes = [StoreAdminJWT]
    permission_classes = [Allowed]
    capability = None


class Session(AdminView):
    def get(self, request):
        return Response({"username": request.user.username, "capabilities": sorted(capabilities(request.user))})

    def post(self, request):
        try:
            token = RefreshToken(request.data.get("refresh"))
            if token.get("scope") != "store_admin":
                raise PermissionDenied()
            user = StoreAdminJWT().get_user(token)
            if user.pk != request.user.pk:
                raise PermissionDenied()
            token.blacklist()
        except TokenError as exc:
            raise InvalidToken() from exc
        return Response(status=204)


class Dashboard(AdminView):
    def get(self, request):
        rights = capabilities(request.user)
        cards = {}
        result = {"cards": cards}
        if "users" in rights:
            cards.update(users=User.objects.count(), active_users=User.objects.filter(is_active=True).count())
        if "catalog" in rights:
            cards.update(artists=Artist.objects.count(), active_stores=m.Store.objects.filter(active=True).count(),
                         products=m.Product.objects.count(), drafts=m.Product.objects.filter(state="DRAFT").count())
        if "orders" in rights:
            cards.update(orders=m.Order.objects.count(),
                         **{row["state"].lower(): row["count"] for row in m.Order.objects.values("state").annotate(count=Count("pk"))})
        if "shipping" in rights:
            cards.update({f"shipment_{row['state'].lower()}": row["count"]
                          for row in m.Shipment.objects.values("state").annotate(count=Count("pk"))})
        if "returns" in rights:
            cards["open_returns"] = m.ReturnRequest.objects.filter(state__in=["REQUESTED", "UNDER_REVIEW"]).count()
        if "finance" in rights:
            ledger = m.RevenueEntry.objects.all()
            cards.update(ledger.aggregate(gross=Sum("gross"), platform=Sum("platform_share"), artist_share=Sum("artist_share")))
            result["sales"] = list(ledger.filter(created_at__gte=timezone.now() - timedelta(days=30))
                                   .annotate(day=TruncDay("created_at")).values("day")
                                   .annotate(total=Sum("gross")).order_by("day"))
            result["top_products"] = list(ledger.filter(kind="SALE").values("line__product_title")
                                          .annotate(total=Sum("quantity")).order_by("-total")[:8])
            result["top_artists"] = list(ledger.values("line__shipment__store__artist__artistname")
                                         .annotate(total=Sum("gross")).order_by("-total")[:8])
        return Response(result)


class Page(PageNumberPagination):
    page_size = 25


class Read(viewsets.ReadOnlyModelViewSet):
    authentication_classes = [StoreAdminJWT]
    permission_classes = [Allowed]
    pagination_class = Page
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    ordering_fields = ["pk"]
    ordering = ["-pk"]
    capability = "catalog"


class Edit(mixins.CreateModelMixin, mixins.UpdateModelMixin, Read):
    http_method_names = ["get", "post", "patch", "head", "options"]

    def persist(self, form, event):
        try:
            with transaction.atomic():
                item = form.save()
                audit(self.request.user, event, item)
        except IntegrityError as exc:
            raise ValidationError("Conflicting or invalid record.") from exc

    def perform_create(self, serializer):
        self.persist(serializer, "store_admin_create")

    def perform_update(self, serializer):
        self.persist(serializer, "store_admin_edit")


class Users(Edit):
    capability = "users"
    queryset = User.objects.select_related("verifiedmobile")
    serializer_class = s.Customer
    search_fields = ["email", "username", "first_name", "last_name", "verifiedmobile__number"]
    ordering_fields = ["pk", "created_at", "email"]

    @transaction.atomic
    def perform_update(self, serializer):
        current = get_object_or_404(User.objects.select_for_update().filter(is_staff=False, is_superuser=False), pk=serializer.instance.pk)
        serializer.instance = current
        super().perform_update(serializer)

    @action(detail=True, url_path="addresses")
    def addresses(self, request, pk=None):
        if "private" not in capabilities(request.user):
            raise PermissionDenied()
        user = self.get_object()
        audit(request.user, "store_admin_read_addresses", user)
        page = self.paginate_queryset(m.CustomerAddress.objects.filter(user=user).order_by("pk").values("id", "details", "is_default"))
        return self.get_paginated_response(page)


class Artists(Edit):
    queryset = Artist.objects.select_related("store")
    serializer_class = s.ArtistProfile
    search_fields = ["artistname", "user__username"]


class Stores(Edit):
    queryset = m.Store.objects.select_related("artist")
    serializer_class = s.Seller
    search_fields = ["name", "artist__artistname"]

    def get_queryset(self):
        qs = super().get_queryset()
        artist = self.request.query_params.get("artist")
        return qs.filter(artist_id=serializers.IntegerField(min_value=1).run_validation(artist)) if artist else qs


class Categories(Edit):
    queryset = m.Category.objects.all()
    serializer_class = s.Category
    search_fields = ["name", "code"]
    ordering = ["position", "pk"]


class Products(Edit):
    queryset = m.Product.objects.select_related("store__artist")
    serializer_class = s.Product
    search_fields = ["title", "slug", "store__artist__artistname"]
    ordering_fields = ["pk", "created_at", "title"]

    def get_queryset(self):
        qs = super().get_queryset()
        store = self.request.query_params.get("store")
        state = self.request.query_params.get("state")
        if store:
            qs = qs.filter(store_id=serializers.IntegerField(min_value=1).run_validation(store))
        return qs.filter(state=state) if state else qs

    @action(detail=True)
    def changes(self, request, pk=None):
        rows = m.VariantChange.objects.filter(variant__product=self.get_object()).order_by("-created_at", "-pk")
        page = self.paginate_queryset(rows.values("id", "variant_id", "before", "after", "created_at"))
        return self.get_paginated_response(page)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def publication(self, request, pk=None):
        state = serializers.ChoiceField(choices=["DRAFT", "APPROVED", "REJECTED"]).run_validation(request.data.get("state"))
        product = get_object_or_404(m.Product.objects.select_for_update(), pk=self.get_object().pk)
        if state == "APPROVED" and (not product.store.active or not product.category.active or not product.variants.filter(active=True).exists()):
            raise ValidationError("An active store and SKU are required.")
        product.state = state
        product.active = state == "APPROVED"
        product.save(update_fields=["state", "active", "updated_at"])
        audit(request.user, "store_admin_publish_" + state.lower(), product)
        if state in {"APPROVED", "REJECTED"}:
            from artist_merchandise.notifications import notify
            notify(product.store.artist, "محصول تأیید شد" if state == "APPROVED" else "محصول رد شد", product.title)
        return Response(self.get_serializer(product).data)


class Variants(Edit):
    queryset = m.Variant.objects.all()
    serializer_class = s.Variant
    search_fields = ["sku", "product__title"]

    def get_queryset(self):
        qs = super().get_queryset()
        product = self.request.query_params.get("product")
        return qs.filter(product_id=serializers.IntegerField(min_value=1).run_validation(product)) if product else qs

    @transaction.atomic
    def persist(self, form, event):
        if form.instance:
            current = get_object_or_404(m.Variant.objects.select_for_update(), pk=form.instance.pk)
            before = services.snapshot_variant(current)
            if "stock" in form.validated_data:
                reserved = current.stock - services.available(current, timezone.now())
                if form.validated_data["stock"] < reserved:
                    raise ValidationError({"stock": "Stock is reserved by open orders."})
            form.instance = current
        else:
            before = {}
        super().persist(form, event)
        services.record_variant(self.request.user, form.instance, before)


class Images(Edit):
    queryset = m.ProductImage.objects.all()
    serializer_class = s.Image

    def get_queryset(self):
        qs = super().get_queryset()
        product = self.request.query_params.get("product")
        return qs.filter(product_id=serializers.IntegerField(min_value=1).run_validation(product)) if product else qs


class OrderSearch(filters.SearchFilter):
    def get_search_fields(self, view, request):
        fields = super().get_search_fields(view, request)
        return fields + (["address__phone"] if {"private", "delivery"} & capabilities(request.user) else [])


class Orders(Read):
    filter_backends = [OrderSearch, filters.OrderingFilter]
    capability = "orders"
    action_capability = {"cancel": "refund", "refund": "refund", "note": "shipping"}
    serializer_class = s.Order
    search_fields = ["id", "user__first_name", "user__last_name", "user__username"]
    ordering_fields = ["pk", "created_at", "total"]
    ordering = ["-created_at", "-pk"]

    def get_queryset(self):
        qs = (m.Order.objects.select_related("payment", "user")
              .annotate(item_count=Sum("shipments__lines__quantity", default=0)))
        if self.action != "list":
            qs = qs.prefetch_related("shipments__lines")
        params = self.request.query_params
        for field, name in (("user_id", "user"), ("shipments__store_id", "store"), ("shipments__store__artist_id", "artist"),
                            ("shipments__lines__variant__product_id", "product")):
            if params.get(name):
                value = serializers.IntegerField(min_value=1).run_validation(params[name])
                qs = qs.filter(pk__in=m.Order.objects.filter(**{field: value}).values("pk"))
        for key in ("after", "before"):
            if params.get(key):
                value = serializers.DateField().run_validation(params[key])
                qs = qs.filter(**{f"created_at__date__{'gte' if key == 'after' else 'lte'}": value})
        if params.get("state"):
            qs = qs.filter(state=params["state"])
        if params.get("payment"):
            qs = qs.filter(payment__status=params["payment"])
        return qs

    def retrieve(self, request, *args, **kwargs):
        order = self.get_object()
        if {"private", "delivery"} & capabilities(request.user):
            audit(request.user, "store_admin_read_order_address", order)
        return Response(self.get_serializer(order).data)

    @action(detail=True)
    def timeline(self, request, pk=None):
        order = self.get_object()
        rows = order.history.order_by("-created_at", "-pk")
        if "shipping" not in capabilities(request.user):
            rows = rows.exclude(current="ADMIN_NOTE")
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(HistorySerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def note(self, request, pk=None):
        order = self.get_object()
        note = serializers.CharField(max_length=300).run_validation(request.data.get("note"))
        m.OrderStatusHistory.objects.create(order=order, actor=request.user, actor_role="ADMIN",
                                            previous=order.state, current="ADMIN_NOTE", note=note)
        audit(request.user, "store_admin_order_note", order)
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()
        services.cancel(order.user, order.pk)
        audit(request.user, "store_admin_order_cancel", order)
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        services.refund(request.user, self.get_object().pk)
        return Response(status=204)


class Shipping(Read):
    capability = "shipping"
    queryset = m.Shipment.objects.all()
    serializer_class = s.Shipment
    search_fields = ["tracking", "order__id", "store__name"]

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        form = ShipmentInput(data=request.data)
        form.is_valid(raise_exception=True)
        shipment = services.shipment_transition(request.user, self.get_object().pk, **form.validated_data, store_admin=True)
        return Response(self.get_serializer(shipment).data)


class Returns(Read):
    capability = "returns"
    queryset = m.ReturnRequest.objects.select_related("shipment").defer("evidence")
    serializer_class = s.Return
    search_fields = ["reason", "state", "shipment__order_id"]

    @action(detail=True)
    def evidence(self, request, pk=None):
        if "delivery" not in capabilities(request.user) and "private" not in capabilities(request.user):
            raise PermissionDenied()
        entry = self.get_object()
        if not entry.evidence:
            return Response(status=404)
        audit(request.user, "store_admin_read_return_evidence", entry)
        return HttpResponse(bytes(entry.evidence), content_type="application/octet-stream", headers={
            "Content-Disposition": 'attachment; filename="return-evidence"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        })

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        state = serializers.ChoiceField(choices=["UNDER_REVIEW", "APPROVED", "REJECTED", "RECEIVED", "REFUNDED"]).run_validation(request.data.get("state"))
        restock = serializers.BooleanField().run_validation(request.data.get("restock", False))
        entry = returns.transition(request.user, self.get_object().pk, state, restock, store_admin=True)
        return Response(self.get_serializer(entry).data)


class Payments(Read):
    capability = "finance"
    queryset = Payment.objects.filter(order__isnull=False).select_related("order")
    serializer_class = s.PaymentRecord
    search_fields = ["ref_id", "purpose", "status", "order__id"]


class Finance(Read):
    capability = "finance"
    queryset = m.RevenueEntry.objects.select_related("line__shipment__store__artist")
    serializer_class = s.Revenue
    search_fields = ["line__shipment__store__artist__artistname", "kind", "line__shipment__order_id"]


class Policy(mixins.CreateModelMixin, Read):
    capability = "settings"

    @transaction.atomic
    def perform_create(self, serializer):
        audit(self.request.user, "store_admin_financial_policy", serializer.save(created_by=self.request.user))


class Commissions(Policy):
    queryset = m.CommissionPolicy.objects.all()
    serializer_class = s.Commission


class Taxes(Policy):
    queryset = m.TaxPolicy.objects.all()
    serializer_class = s.Tax


class SEO(Edit):
    capability = "settings"
    serializer_class = s.StoreSEO
    queryset = SEOPage.objects.filter(page_type__in=["STORE_PRODUCT", "STORE_CATEGORY", "STORE_ARTIST"])
    search_fields = ["title", "slug", "object_id"]
