import re
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from core.models import TimeStampedModel


def validate_indian_pincode(value):
    if not re.match(r"^[1-9][0-9]{5}$", str(value).strip()):
        raise ValidationError("Enter a valid 6-digit Indian pincode.")


def validate_indian_phone(value):
    cleaned = re.sub(r"[\s\-\+]", "", str(value))
    if not re.match(r"^(91)?[6-9][0-9]{9}$", cleaned):
        raise ValidationError("Enter a valid 10-digit Indian mobile number.")


class User(AbstractUser):
    """Custom user model with email, phone, and language preference."""

    LANGUAGE_CHOICES = [
        ("en", "English"),
        ("or", "ଓଡ଼ିଆ (Odia)"),
    ]

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    preferred_language = models.CharField(
        max_length=5, choices=LANGUAGE_CHOICES, default="en"
    )
    is_newsletter_subscribed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["email"]),
        ]

    def __str__(self):
        return self.get_full_name() or self.email or self.username


class Address(TimeStampedModel):
    """Saved shipping/billing addresses for a customer."""

    ADDRESS_TYPES = [
        ("HOME", "Home"),
        ("WORK", "Work"),
        ("OTHER", "Other"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="addresses"
    )
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, validators=[validate_indian_phone])
    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(max_length=255, blank=True)
    landmark = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10, validators=[validate_indian_pincode])
    country = models.CharField(max_length=80, default="India")
    address_type = models.CharField(max_length=10, choices=ADDRESS_TYPES, default="HOME")
    is_default_shipping = models.BooleanField(default=False)
    is_default_billing = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default_shipping", "-updated_at"]
        verbose_name_plural = "Addresses"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default_shipping:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(
                is_default_shipping=False
            )
        if self.is_default_billing:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(
                is_default_billing=False
            )

    def __str__(self):
        return f"{self.full_name} — {self.city}, {self.pincode}"
