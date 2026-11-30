from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from artist_merchandise.models import Category, Product, Store
from artists.models import Artist
from .access import capabilities
from .views import AdminView, Page


class Lookup(AdminView):
    def get(self, request, kind):
        rights = capabilities(request.user)
        allowed = {
            "artists": {"catalog", "orders", "finance", "artist_payouts"},
            "stores": {"catalog", "settings", "orders"},
            "products": {"catalog", "settings", "orders"},
            "categories": {"catalog", "settings"},
            "users": {"catalog", "users"},
        }
        if not rights.intersection(allowed.get(kind, set())):
            raise PermissionDenied()
        models = {
            "artists": (Artist, "artistname", "profile_pic"), "stores": (Store, "name", "logo"),
            "products": (Product, "title", None), "categories": (Category, "name", None),
            "users": (get_user_model(), "username", None),
        }
        model, label, image = models[kind]
        rows = model.objects.all()
        if kind == "products":
            rows = rows.prefetch_related("images")
        if key := request.query_params.get("selected"):
            if kind != "categories":
                key = serializers.IntegerField(min_value=1, max_value=2**63-1).run_validation(key)
            rows = rows.filter(pk=key)
        else:
            if kind == "categories":
                rows = rows.filter(active=True)
            if kind == "users":
                rows = rows.filter(is_active=True, artist_profile__isnull=True)
            if kind == "artists" and request.query_params.get("purpose") == "store-owner":
                rows = rows.filter(store__isnull=True, user__is_active=True)
            if term := request.query_params.get("q", "").strip()[:100]:
                query = Q(**{label + "__icontains": term})
                if kind == "users":
                    query |= Q(email__icontains=term) | Q(first_name__icontains=term) | Q(last_name__icontains=term)
                rows = rows.filter(query)
        pager = Page()
        entries = []
        for row in pager.paginate_queryset(rows.order_by(label, "pk"), request):
            media = getattr(row, image, None) if image else None
            if kind == "products":
                gallery = list(row.images.all())
                media = gallery[0].image if gallery else None
            entries.append({"value": str(row.pk), "label": str(getattr(row, label)),
                            "image": request.build_absolute_uri(media.url) if media else None,
                            "disabled": kind in {"categories", "users"} and not getattr(row, "active" if kind == "categories" else "is_active")})
        return pager.get_paginated_response(entries)
