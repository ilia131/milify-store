from django.http import JsonResponse
from django.urls import path
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.routers import SimpleRouter

from .views import EventViewSet, OrderViewSet, RevenueViewSet, WalletViewSet


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def bank_callback(request):
    return JsonResponse({"code": "gateway_deferred"}, status=503)


router = SimpleRouter(use_regex_path=False)
router.register("live-events", EventViewSet, basename="live-event")
router.register("tickets", OrderViewSet, basename="ticket-order")
router.register("wallet", WalletViewSet, basename="event-wallet")
router.register("live-event-revenue", RevenueViewSet, basename="live-event-revenue")

urlpatterns = [*router.urls, path("payments/callback/", bank_callback)]
