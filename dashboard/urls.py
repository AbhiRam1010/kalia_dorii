from django.urls import path
from dashboard import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("products/", views.product_list, name="products"),
    path("products/new/", views.product_edit, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/archive/", views.product_archive, name="product_archive"),
    path("orders/", views.order_list, name="orders"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
    path("inventory/", views.inventory_view, name="inventory"),
    path("customers/", views.customers_view, name="customers"),
    path("promotions/", views.promotions_view, name="promotions"),
]
