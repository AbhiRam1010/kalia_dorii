from django.urls import path
from catalog import views

app_name = "catalog"

urlpatterns = [
    path("", views.shop, name="shop"),
    path("wishlist/toggle/", views.toggle_wishlist, name="toggle_wishlist"),
    path("api/products/", views.ProductListAPIView.as_view(), name="api_products"),
    path("api/products/<slug:slug>/", views.ProductDetailAPIView.as_view(), name="api_product_detail"),
    path("<slug:slug>/", views.product_detail, name="product_detail"),
]
