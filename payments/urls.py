from django.urls import path
from payments import views

app_name = "payments"

urlpatterns = [
    path("razorpay/verify/", views.razorpay_verify, name="razorpay_verify"),
    path("razorpay/failed/", views.razorpay_failed, name="razorpay_failed"),
    path("razorpay/webhook/", views.razorpay_webhook, name="razorpay_webhook"),
]
