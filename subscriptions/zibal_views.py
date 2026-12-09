from urllib.parse import urlencode

from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from artist_merchandise import zibal as gateway

from . import zibal
from .entitlements import active_listening_subscriptions, listening_subscriptions
from .models import Payment
from .serializers import SubscriptionSerializer

PRIVATE = {"Cache-Control": "private, no-store"}


class CheckoutInput(serializers.Serializer):
    plan_id = serializers.UUIDField()
    request_key = serializers.UUIDField()
    client = serializers.ChoiceField(choices=["desktop", "pwa"])


def receipt(payment):
    return {
        "id": payment.pk,
        "status": payment.status,
        "amount": str(payment.amount),
        "subscription": SubscriptionSerializer(payment.subscription).data,
        "checkout_url": gateway.checkout_url(payment) if payment.authority and payment.status == "PENDING" else None,
    }


class SubscriptionCheckout(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = CheckoutInput(data=request.data)
        data.is_valid(raise_exception=True)
        payment = zibal.start(request.user, **data.validated_data)
        return Response(receipt(payment), headers=PRIVATE)


class SubscriptionReceipt(APIView):
    permission_classes = [IsAuthenticated]

    def get_payment(self, request, pk):
        return get_object_or_404(Payment, pk=pk, user=request.user, purpose=zibal.PURPOSE)

    def get(self, request, pk):
        return Response(receipt(self.get_payment(request, pk)), headers=PRIVATE)

    def post(self, request, pk):
        payment = self.get_payment(request, pk)
        try:
            payment = zibal.verify(payment.pk)
        except gateway.GatewayUnavailable:
            pass
        return Response(receipt(payment), headers=PRIVATE)


class SubscriptionCallback(APIView):
    # Zibal returns through the user's browser. Only server-side verification settles payment.
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        client = request.query_params.get("client", "pwa")
        if client not in ("desktop", "pwa") or not (origin := zibal.result_origin(client)):
            raise NotFound()
        authority = gateway.positive_number(request.query_params.get("trackId"))
        if not authority:
            raise NotFound()
        payment = get_object_or_404(Payment, purpose=zibal.PURPOSE, authority=authority)
        try:
            zibal.verify(payment.pk)
        except gateway.GatewayUnavailable:
            pass
        path = "/payment" if client == "desktop" else "/browse/trackpacks"
        response = HttpResponseRedirect(f"{origin}{path}?{urlencode({'payment': payment.pk})}")
        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "no-referrer"
        return response


class ListeningEntitlement(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        user = request.user
        active = subscription = None
        if user.is_authenticated:
            active = active_listening_subscriptions(user).select_related("plan").order_by("-expires_at").first()
            subscription = active or listening_subscriptions(user).select_related("plan").filter(
                status__in=["ACTIVE", "EXPIRED"], expires_at__lte=timezone.now(),
            ).order_by("-expires_at").first()
        return Response({
            "audio_ad_free": bool(active),
            "subscription": SubscriptionSerializer(subscription).data if subscription else None,
        }, headers=PRIVATE)
