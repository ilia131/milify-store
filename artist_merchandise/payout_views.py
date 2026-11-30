from cryptography.fernet import InvalidToken
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.db.models import Count, Q
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from live_events.services import audit
from store_admin.access import StoreAdminJWT, capabilities
from rest_framework.exceptions import PermissionDenied
from .models import ArtistBankAccount, ArtistPayout, Store
from .payouts import PayoutUnavailable, amount_sum, cipher, minimum, request_payout, totals, transition, verify_iban
from .views import Pagination

MONEY = {"max_digits": 14, "decimal_places": 0, "min_value": 1}


class AccountInput(serializers.Serializer):
    iban = serializers.CharField(max_length=48)
    holder = serializers.CharField(max_length=160)

    def validate_iban(self, value):
        return verify_iban(value)


class PayoutInput(serializers.Serializer):
    amount = serializers.DecimalField(**MONEY)
    destination = serializers.IntegerField(min_value=1)
    request_key = serializers.UUIDField()
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class AdminInput(serializers.Serializer):
    operation = serializers.ChoiceField(choices=["approve", "reject", "pay", "note"])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
    amount = serializers.DecimalField(required=False, **MONEY)
    paid_at = serializers.DateTimeField(required=False)
    bank_reference = serializers.RegexField(regex=r"^[A-Za-z0-9_-]{3,100}$", required=False)
    receipt = serializers.FileField(required=False)

    def validate(self, data):
        if data["operation"] == "pay" and not {"amount", "paid_at", "bank_reference"} <= data.keys():
            raise serializers.ValidationError("مبلغ، تاریخ و شمارهٔ پیگیری بانکی الزامی هستند.")
        if data["operation"] in {"note", "reject"} and not data.get("note"):
            raise serializers.ValidationError("توضیح الزامی است.")
        return data


def data_for(form, request):
    instance = form(data=request.data)
    instance.is_valid(raise_exception=True)
    return instance.validated_data


def current_store(user):
    return get_object_or_404(Store, artist__user=user)


def account_data(account):
    return {"id": account.pk, "holder": account.holder, "last_four": account.last_four}


def payout_data(payout, *, admin=False):
    history = payout.history if admin else [
        {key: value for key, value in event.items() if key != "actor"}
        for event in payout.history if event["event"] != "INTERNAL"
    ]
    artist = payout.store.artist
    return {
        "reference": str(payout.reference), "amount": str(payout.amount), "state": payout.state,
        "created_at": payout.created_at, "note": payout.note, "history": history,
        "destination": account_data(payout.destination), "paid_at": payout.paid_at, "bank_reference": payout.bank_reference,
        **({"artist": artist.artistname, "image": artist.profile_pic.url if artist.profile_pic else None,
            "has_receipt": bool(payout.encrypted_receipt)} if admin else {}),
    }


def paginate(request, rows, transform):
    pager = Pagination()
    return pager.get_paginated_response([transform(row) for row in pager.paginate_queryset(rows, request)])


def list_rows():
    return ArtistPayout.objects.select_related("store__artist", "destination").order_by("-created_at", "-pk")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def artist_bank_accounts(request):
    store = current_store(request.user)
    if request.method == "POST":
        data = data_for(AccountInput, request)
        iban = data["iban"]
        account = ArtistBankAccount.objects.create(store=store, holder=data["holder"], last_four=iban[-4:],
                                                    encrypted_iban=cipher().encrypt(iban.encode()).decode())
        audit(request.user, "artist_payout_account_added", account)
        return Response(account_data(account), status=201)
    return paginate(request, ArtistBankAccount.objects.filter(store=store, active=True).order_by("-pk"), account_data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def artist_payouts(request):
    store = current_store(request.user)
    if request.method == "POST":
        data = data_for(PayoutInput, request)
        destination = get_object_or_404(ArtistBankAccount, store=store, pk=data.pop("destination"), active=True)
        return Response(payout_data(request_payout(store, request.user, destination, **data)), status=201)
    return paginate(request, list_rows().filter(store=store), payout_data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def artist_balance(request):
    return Response({key: str(value) for key, value in {
        **totals(current_store(request.user)), "minimum": minimum(),
    }.items() if key != "net_released"})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def artist_cancel(request, reference):
    payout = get_object_or_404(list_rows(), store=current_store(request.user), reference=reference)
    return Response(payout_data(transition(payout, request.user, "cancel", {})))


class AdminPayoutView(APIView):
    authentication_classes = [StoreAdminJWT]
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if "artist_payouts" not in capabilities(request.user):
            raise PermissionDenied()


class AdminPayoutList(AdminPayoutView):
    def get(self, request):
        results = list_rows()
        query = request.query_params
        if query.get("artist"):
            artist = serializers.IntegerField(min_value=1, max_value=2**63-1).run_validation(query["artist"])
            results = results.filter(store__artist_id=artist)
        if term := query.get("q", "").strip()[:120]:
            results = results.filter(Q(store__artist__artistname__icontains=term) | Q(reference__icontains=term))
        if query.get("state"):
            results = results.filter(state=serializers.ChoiceField(choices=ArtistPayout.State.choices).run_validation(query["state"]))
        for param, lookup, field in (
            ("after", "created_at__date__gte", serializers.DateField()),
            ("before", "created_at__date__lte", serializers.DateField()),
            ("minimum", "amount__gte", serializers.DecimalField(**MONEY)),
            ("maximum", "amount__lte", serializers.DecimalField(**MONEY)),
        ):
            if query.get(param):
                results = results.filter(**{lookup: field.run_validation(query[param])})
        order = {"old": "created_at", "lowest": "amount", "highest": "-amount"}.get(query.get("sort"), "-created_at")
        return paginate(request, results.order_by(order, "-pk"), lambda item: payout_data(item, admin=True))


class AdminPayoutStats(AdminPayoutView):
    def get(self, request):
        rows = ArtistPayout.objects.all()
        return Response({
            "states": list(rows.values("state").annotate(count=Count("pk")).order_by("state")),
            "total": rows.count(),
            "awaiting_payment": str(amount_sum(rows.filter(state="APPROVED"), "amount")),
            "paid": str(amount_sum(rows.filter(state="PAID"), "amount")),
        })


class AdminPayoutDetail(AdminPayoutView):
    def get(self, request, reference):
        payout = get_object_or_404(list_rows(), reference=reference)
        try:
            iban = cipher().decrypt(payout.destination.encrypted_iban.encode()).decode()
        except InvalidToken:
            raise PayoutUnavailable() from None
        audit(request.user, "artist_payout_destination_read", payout)
        return Response({**payout_data(payout, admin=True), "iban": iban,
                         "balance": {key: str(value) for key, value in totals(payout.store).items()}},
                        headers={"Cache-Control": "private, no-store"})

    def post(self, request, reference):
        data = data_for(AdminInput, request)
        payout = get_object_or_404(list_rows(), reference=reference)
        return Response(payout_data(transition(payout, request.user, data.pop("operation"), data), admin=True))


class AdminPayoutReceipt(AdminPayoutView):
    def get(self, request, reference):
        payout = get_object_or_404(list_rows().filter(encrypted_receipt__isnull=False), reference=reference)
        try:
            content = cipher().decrypt(bytes(payout.encrypted_receipt))
        except InvalidToken:
            raise PayoutUnavailable() from None
        audit(request.user, "artist_payout_receipt_read", payout)
        return HttpResponse(content, content_type="image/jpeg", headers={
            "Cache-Control": "private, no-store", "Content-Disposition": "attachment; filename=receipt.jpg",
            "X-Content-Type-Options": "nosniff",
        })
