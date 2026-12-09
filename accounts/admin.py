from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from accounts.models import Address, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "phone", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("KALIA DORI", {"fields": ("phone", "preferred_language", "is_newsletter_subscribed")}),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "city", "state", "pincode", "is_default_shipping")
