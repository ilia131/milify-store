from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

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
    path("merchandise-payments/callback/", views.callback),
    path("payments/zibal/callback/", views.zibal_callback, name="merchandise-zibal-callback"),
    path("merchandise-payments/providers/", views.providers),
]
