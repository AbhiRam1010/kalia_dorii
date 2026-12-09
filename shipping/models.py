from decimal import Decimal
from django.db import models
from core.models import TimeStampedModel


class ShippingZone(TimeStampedModel):
    """Configurable shipping rates by Indian state / region with future international support."""

    name = models.CharField(max_length=120)
    states = models.TextField(
        blank=True,
        help_text="Comma-separated state names (e.g., Odisha, West Bengal) or ALL for default.",
    )
    country = models.CharField(max_length=80, default="India")
    base_rate = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("149.00")
    )
    free_shipping_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("2499.00")
    )
    estimated_days_min = models.PositiveSmallIntegerField(default=3)
    estimated_days_max = models.PositiveSmallIntegerField(default=6)
    cod_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["base_rate", "name"]

    def __str__(self):
        return f"{self.name} (₹{self.base_rate})"


class Shipment(TimeStampedModel):
    """Tracking and dispatch details attached to an order."""

    order = models.OneToOneField(
        "orders.Order", on_delete=models.CASCADE, related_name="shipment"
    )
    carrier_name = models.CharField(max_length=120, blank=True, default="Delhivery Heritage Express")
    tracking_number = models.CharField(max_length=120, blank=True)
    tracking_url = models.URLField(blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    estimated_delivery = models.DateField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"Shipment for {self.order.order_number}"
