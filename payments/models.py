from django.db import models
from core.models import TimeStampedModel


class PaymentTransaction(TimeStampedModel):
    """Stores Razorpay / COD payment intents, signatures, and reconciliation states."""

    GATEWAY_CHOICES = [
        ("RAZORPAY", "Razorpay"),
        ("COD", "Cash on Delivery"),
    ]

    STATUS_CHOICES = [
        ("CREATED", "Created"),
        ("AUTHORIZED", "Authorized"),
        ("CAPTURED", "Captured"),
        ("FAILED", "Failed"),
        ("CANCELLED", "Cancelled"),
        ("REFUNDED", "Refunded"),
    ]

    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE, related_name="transactions"
    )
    gateway = models.CharField(max_length=20, choices=GATEWAY_CHOICES, default="RAZORPAY")
    razorpay_order_id = models.CharField(
        max_length=120, unique=True, null=True, blank=True
    )
    razorpay_payment_id = models.CharField(
        max_length=120, unique=True, null=True, blank=True
    )
    razorpay_signature = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default="INR")
    method_detail = models.CharField(
        max_length=60,
        blank=True,
        help_text="e.g. upi, card, netbanking, wallet, cod",
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="CREATED", db_index=True
    )
    idempotency_key = models.CharField(
        max_length=120, unique=True, null=True, blank=True
    )
    raw_response = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["razorpay_order_id"]),
            models.Index(fields=["razorpay_payment_id"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.order.order_number} · {self.gateway} · {self.status}"


class WebhookEvent(TimeStampedModel):
    """Idempotency ledger for Razorpay webhook deliveries."""

    event_id = models.CharField(max_length=120, unique=True)
    event_type = models.CharField(max_length=80)
    razorpay_order_id = models.CharField(max_length=120, blank=True)
    razorpay_payment_id = models.CharField(max_length=120, blank=True)
    payload = models.JSONField(default=dict)
    processed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event_type} ({self.event_id})"
