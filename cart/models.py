from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from core.models import TimeStampedModel


class Cart(TimeStampedModel):
    """Persistent cart for authenticated users and session-backed cart for guests."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="cart",
    )
    session_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    coupon = models.ForeignKey(
        "promotions.Coupon",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carts",
    )

    class Meta:
        indexes = [
            models.Index(fields=["session_key"]),
        ]

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        return sum(
            (item.line_total for item in self.items.select_related("variant", "variant__product")),
            Decimal("0.00"),
        )

    def __str__(self):
        owner = self.user.email if self.user else f"session:{self.session_key}"
        return f"Cart ({owner})"


class CartItem(TimeStampedModel):
    """Individual variant line item inside a shopping bag."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.CASCADE, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "variant"], name="unique_cart_variant"
            )
        ]
        ordering = ["created_at"]

    @property
    def unit_price(self):
        return self.variant.effective_price

    @property
    def line_total(self):
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))

    def __str__(self):
        return f"{self.variant.sku} × {self.quantity}"
