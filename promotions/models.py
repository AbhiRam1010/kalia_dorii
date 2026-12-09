from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel


class Coupon(TimeStampedModel):
    """Promotional discount codes with category restrictions and usage limits."""

    DISCOUNT_TYPES = [
        ("PERCENT", "Percentage (%)"),
        ("FLAT", "Flat Amount (₹)"),
    ]

    code = models.CharField(max_length=40, unique=True)
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(
        max_length=10, choices=DISCOUNT_TYPES, default="PERCENT"
    )
    discount_value = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    min_order_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    max_discount_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    usage_limit = models.PositiveIntegerField(
        null=True, blank=True, help_text="Leave blank for unlimited uses."
    )
    used_count = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField(null=True, blank=True)
    applicable_categories = models.ManyToManyField(
        "catalog.Category", blank=True, related_name="coupons"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["code", "is_active"])]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def validate_for_cart(self, subtotal, cart_items=None):
        """Return (is_valid, message, discount_amount)."""
        now = timezone.now()
        if not self.is_active:
            return False, "This coupon code is no longer active.", Decimal("0.00")
        if self.valid_from and now < self.valid_from:
            return False, "This coupon is not active yet.", Decimal("0.00")
        if self.valid_until and now > self.valid_until:
            return False, "This coupon has expired.", Decimal("0.00")
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False, "This coupon has reached its maximum usage limit.", Decimal("0.00")
        if subtotal < self.min_order_amount:
            return (
                False,
                f"Minimum order of ₹{self.min_order_amount:,.0f} required for this coupon.",
                Decimal("0.00"),
            )

        eligible_subtotal = subtotal
        restricted_cats = list(self.applicable_categories.values_list("id", flat=True))
        if restricted_cats and cart_items is not None:
            eligible_subtotal = sum(
                (
                    item.line_total
                    for item in cart_items
                    if item.variant.product.category_id in restricted_cats
                ),
                Decimal("0.00"),
            )
            if eligible_subtotal <= 0:
                return (
                    False,
                    "This coupon is not applicable to the collections in your bag.",
                    Decimal("0.00"),
                )

        if self.discount_type == "PERCENT":
            discount = (eligible_subtotal * self.discount_value / Decimal("100")).quantize(
                Decimal("0.01")
            )
            if self.max_discount_amount is not None:
                discount = min(discount, self.max_discount_amount)
        else:
            discount = min(self.discount_value, eligible_subtotal)

        return True, f"Coupon {self.code} applied.", discount

    def __str__(self):
        return f"{self.code} ({self.discount_value} {self.discount_type})"


class HeroBanner(TimeStampedModel):
    """Manageable editorial banners for the homepage hero and campaign strips."""

    title = models.CharField(max_length=180)
    title_or = models.CharField(max_length=180, blank=True)
    eyebrow = models.CharField(
        max_length=100, default="PURI HERITAGE · ROOTED IN FAITH"
    )
    subtitle = models.TextField(blank=True)
    subtitle_or = models.TextField(blank=True)
    cta_text = models.CharField(max_length=60, default="Explore Collection")
    cta_url = models.CharField(max_length=255, default="/shop/")
    secondary_cta_text = models.CharField(max_length=60, blank=True)
    secondary_cta_url = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to="banners/", blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self):
        return self.title


class NewsletterSubscriber(TimeStampedModel):
    """Email subscribers for KALIA DORI heritage releases and stories."""

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.email
