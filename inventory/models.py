from django.conf import settings
from django.db import models
from core.models import TimeStampedModel


class StockMovement(TimeStampedModel):
    """Immutable audit log of every stock and reservation change per variant."""

    MOVEMENT_TYPES = [
        ("INITIAL", "Initial Stock"),
        ("RESTOCK", "Restock / Purchase"),
        ("SALE", "Order Confirmed Sale"),
        ("RESERVE", "Checkout Reservation"),
        ("RELEASE", "Reservation Released"),
        ("CANCEL_RETURN", "Cancelled / Returned Restock"),
        ("ADJUSTMENT", "Manual Adjustment"),
        ("DAMAGE", "Damaged / Write-off"),
    ]

    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="stock_movements",
    )
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity_change = models.IntegerField(
        help_text="Positive for additions, negative for deductions."
    )
    stock_before = models.PositiveIntegerField()
    stock_after = models.PositiveIntegerField()
    reserved_before = models.PositiveIntegerField(default=0)
    reserved_after = models.PositiveIntegerField(default=0)
    reference_type = models.CharField(max_length=60, blank=True)
    reference_id = models.CharField(max_length=80, blank=True)
    unit_cost = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["variant", "-created_at"]),
            models.Index(fields=["movement_type"]),
        ]

    def __str__(self):
        return f"{self.variant.sku} [{self.movement_type}] {self.quantity_change:+d}"


class LowStockAlert(TimeStampedModel):
    """Tracks variants falling below their configured threshold."""

    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="low_stock_alerts",
    )
    stock_at_alert = models.PositiveIntegerField()
    threshold = models.PositiveIntegerField()
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["is_resolved", "-created_at"]

    def __str__(self):
        status = "Resolved" if self.is_resolved else "Active"
        return f"Low Stock ({status}): {self.variant.sku} ({self.stock_at_alert}/{self.threshold})"
