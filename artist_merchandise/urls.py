from django.urls import path
from rest_framework.routers import SimpleRouter

from . import payout_views, views
from .seller import seller_destination, seller_identity, seller_notifications, seller_order, seller_orders, seller_report, seller_revenue

router = SimpleRouter()
for route, view in [
    ("artist-merchandise", views.CatalogViewSet), ("merchandise-categories", views.CategoriesViewSet),
    ("artist-stores", views.StoreViewSet), ("artist-store-products", views.ManageProductsViewSet),
    ("customer-addresses", views.AddressViewSet), ("cart", views.CartViewSet), ("orders", views.OrdersViewSet), ("shipping", views.ShippingViewSet),
    ("merchandise-revenue", views.RevenueViewSet), ("shipments", views.ShippingViewSet), ("returns", views.ReturnViewSet),
]:
    router.register(route, view, basename=route)
urlpatterns = [
    *router.urls,
    path("artist/store/payout-accounts/", payout_views.artist_bank_accounts),
    path("artist/store/payouts/", payout_views.artist_payouts),
    path("artist/store/payout-balance/", payout_views.artist_balance),
    path("artist/store/payouts/<uuid:reference>/cancel/", payout_views.artist_cancel),
    path("artist/store/report/", seller_report),
    path("artist/store/identity/", seller_identity),
    path("artist/store/notifications/", seller_notifications),
    path("artist/store/orders/", seller_orders),
    path("artist/store/orders/<int:pk>/", seller_order),
    path("artist/store/orders/<int:pk>/destination/", seller_destination),
    path("artist/store/revenue/", seller_revenue),
    path("merchandise-payments/callback/", views.callback),
    path("payments/zibal/callback/", views.zibal_callback, name="merchandise-zibal-callback"),
    path("merchandise-payments/providers/", views.providers),
]
