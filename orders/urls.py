from django.urls import path
from orders import views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("confirmation/<str:order_number>/", views.order_confirmation, name="order_confirmation"),
    path("<str:order_number>/", views.order_detail, name="order_detail"),
    path("<str:order_number>/cancel/", views.cancel_order, name="cancel_order"),
    path("<str:order_number>/invoice/", views.order_invoice, name="order_invoice"),
]
