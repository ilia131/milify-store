from django.urls import path
from rest_framework.routers import SimpleRouter

from . import schema  # Registers the admin bearer security scheme.
from . import views
from .lookups import Lookup
from artist_merchandise.payout_views import AdminPayoutDetail, AdminPayoutList, AdminPayoutReceipt, AdminPayoutStats

router = SimpleRouter()
for route, view in {
    "users": views.Users, "artists": views.Artists, "stores": views.Stores, "categories": views.Categories,
    "products": views.Products, "variants": views.Variants, "images": views.Images, "orders": views.Orders,
    "shipping": views.Shipping, "returns": views.Returns, "payments": views.Payments, "finance": views.Finance,
    "commissions": views.Commissions, "taxes": views.Taxes, "seo": views.SEO,
}.items():
    router.register(route, view, basename=f"store-admin-{route}")

urlpatterns = [
    path("lookup/<str:kind>/", Lookup.as_view()),
    path("artist-payouts/", AdminPayoutList.as_view()),
    path("artist-payouts/stats/", AdminPayoutStats.as_view()),
    path("artist-payouts/<uuid:reference>/", AdminPayoutDetail.as_view()),
    path("artist-payouts/<uuid:reference>/receipt/", AdminPayoutReceipt.as_view()),
    path("login/", views.Login.as_view()), path("refresh/", views.Refresh.as_view()),
    path("session/", views.Session.as_view()), path("dashboard/", views.Dashboard.as_view()), *router.urls,
]
