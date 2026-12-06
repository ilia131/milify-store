from urllib.parse import urlsplit

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from artist_merchandise.models import Category, Product, Store

from .models import SEOPage

ORIGIN = "https://store.milify.ir"


def products():
    return Product.objects.filter(state="APPROVED", active=True, category__active=True, store__active=True, variants__active=True).distinct()


def product_path(obj):
    return f"/product/{obj.slug}-{obj.pk}"


def category_path(code):
    return f"/category/{code.lower()}"


def artist_path(pk):
    return f"/artist/{pk}"


@api_view(["GET"])
@permission_classes([AllowAny])
def metadata(request, entity, key):
    image = None
    if entity == "product":
        if not key.isascii() or not key.isdecimal():
            return Response(status=404)
        obj = get_object_or_404(products(), pk=key)
        title, description, path = obj.title, obj.description, product_path(obj)
        photo = obj.images.first()
        image = photo.image if photo else None
    elif entity == "category":
        obj = get_object_or_404(Category, code__iexact=key, active=True)
        title, description, path = obj.name, f"محصولات {obj.name} در فروشگاه میلی‌فای", category_path(obj.code)
    elif entity == "artist":
        if not key.isascii() or not key.isdecimal():
            return Response(status=404)
        obj = get_object_or_404(Store.objects.select_related("artist"), active=True, pk=key)
        title, description, path = obj.name, obj.description or obj.artist.bio, artist_path(obj.pk)
        image = obj.banner or obj.artist.profile_pic
    else:
        return Response(status=404)
    override = SEOPage.objects.filter(page_type="STORE_" + entity.upper(), object_id=str(obj.pk), is_active=True).first()
    image_url = request.build_absolute_uri(image.url) if image else None
    canonical = ORIGIN + path
    if override and override.canonical_url:
        url = urlsplit(override.canonical_url)
        if url.scheme == "https" and url.netloc == "store.milify.ir" and not url.query and not url.fragment:
            canonical = ORIGIN + (url.path.rstrip("/") or "/")
    if override:
        title, description = override.title or title, override.description or description
    indexable = not override or (override.is_indexable and "noindex" not in override.robots.lower().replace(" ", "").split(","))
    return Response({
        "title": title, "description": description[:160], "canonical": canonical, "image": image_url,
        "indexable": indexable, "keywords": override.keywords if override else "",
        "og_title": (override.og_title if override else "") or title,
        "og_description": (override.og_description if override else "") or description[:160],
        "og_image": (override.og_image if override else "") or image_url,
        "twitter_title": (override.twitter_title if override else "") or title,
        "twitter_description": (override.twitter_description if override else "") or description[:160],
        "twitter_image": (override.twitter_image if override else "") or image_url,
    })



@api_view(["GET"])
@permission_classes([AllowAny])
def sitemap(request):
    suppressed = {"STORE_PRODUCT": set(), "STORE_CATEGORY": set(), "STORE_ARTIST": set()}
    rows = SEOPage.objects.filter(page_type__in=suppressed, is_active=True).values_list(
        "page_type", "object_id", "is_indexable", "robots",
    )
    for kind, key, indexable, robots in rows:
        if not indexable or "noindex" in robots.lower().replace(" ", "").split(","):
            suppressed[kind].add(key)
    paths = ["/"]
    paths.extend(product_path(obj) for obj in products().only("pk", "slug").iterator() if str(obj.pk) not in suppressed["STORE_PRODUCT"])
    paths.extend(category_path(code) for code in Category.objects.filter(active=True).values_list("code", flat=True).iterator() if str(code) not in suppressed["STORE_CATEGORY"])
    paths.extend(artist_path(pk) for pk in Store.objects.filter(active=True).values_list("pk", flat=True).iterator() if str(pk) not in suppressed["STORE_ARTIST"])
    return Response([ORIGIN + path for path in paths])
