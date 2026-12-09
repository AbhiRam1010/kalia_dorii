from django.urls import path
from core import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("language/", views.switch_language, name="switch_language"),
    path("newsletter/subscribe/", views.newsletter_subscribe, name="newsletter_subscribe"),
    path("about/", views.about, name="about"),
    path("our-artisans/", views.artisans, name="artisans"),
    path("our-craftsmanship/", views.craftsmanship, name="craftsmanship"),
    path("contact/", views.contact, name="contact"),
    path("shipping-policy/", views.policy_page, {"policy_type": "shipping"}, name="shipping_policy"),
    path("return-policy/", views.policy_page, {"policy_type": "returns"}, name="return_policy"),
    path("privacy-policy/", views.policy_page, {"policy_type": "privacy"}, name="privacy_policy"),
    path("terms-and-conditions/", views.policy_page, {"policy_type": "terms"}, name="terms"),
    path("faq/", views.faq, name="faq"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
]
