import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel


class Order(TimeStampedModel):
    """Complete customer order lifecycle with shipping, billing, and stock lock state."""

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PAYMENT_PENDING", "Payment Pending"),
        ("CONFIRMED", "Confirmed"),
        ("PROCESSING", "Processing"),
        ("PACKED", "Packed"),
        ("SHIPPED", "Shipped"),
        ("OUT_FOR_DELIVERY", "Out for Delivery"),
        ("DELIVERED", "Delivered"),
        ("CANCELLED", "Cancelled"),
        ("RETURNED", "Returned"),
        ("REFUNDED", "Refunded"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("RAZORPAY", "Razorpay (UPI / Cards / NetBanking / Wallets)"),
        ("COD", "Cash on Delivery"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("UNPAID", "Unpaid"),
        ("PENDING", "Pending"),
        ("PAID", "Paid"),
        ("FAILED", "Failed"),
        ("REFUNDED", "Refunded"),
        ("PARTIALLY_REFUNDED", "Partially Refunded"),
    ]

    order_number = models.CharField(max_length=32, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    guest_email = models.EmailField(blank=True)

    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default="PENDING", db_index=True
    )
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES, default="RAZORPAY"
    )
    payment_status = models.CharField(
        max_length=24, choices=PAYMENT_STATUS_CHOICES, default="UNPAID", db_index=True
    )

    # Shipping Address Snapshot
    shipping_full_name = models.CharField(max_length=150)
    shipping_phone = models.CharField(max_length=20)
    shipping_email = models.EmailField()
    shipping_address_line_1 = models.CharField(max_length=255)
    shipping_address_line_2 = models.CharField(max_length=255, blank=True)
    shipping_landmark = models.CharField(max_length=150, blank=True)
    shipping_city = models.CharField(max_length=100)
    shipping_state = models.CharField(max_length=100)
    shipping_pincode = models.CharField(max_length=10)
    shipping_country = models.CharField(max_length=80, default="India")

    # Billing Address Snapshot
    billing_same_as_shipping = models.BooleanField(default=True)
    billing_full_name = models.CharField(max_length=150, blank=True)
    billing_address_line_1 = models.CharField(max_length=255, blank=True)
    billing_city = models.CharField(max_length=100, blank=True)
    billing_state = models.CharField(max_length=100, blank=True)
    billing_pincode = models.CharField(max_length=10, blank=True)
    billing_country = models.CharField(max_length=80, default="India")

    # Financials (INR)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    shipping_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    cod_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    tax_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    total_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    coupon_code = models.CharField(max_length=40, blank=True)

    # Stock lifecycle flags
    stock_reserved = models.BooleanField(default=False)
    stock_committed = models.BooleanField(default=False)
    reservation_expires_at = models.DateTimeField(null=True, blank=True)

    customer_notes = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    refund_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    refund_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["order_number"]),
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["payment_status", "-created_at"]),
            models.Index(fields=["shipping_email"]),
        ]

    @staticmethod
    def generate_order_number():
        date_part = timezone.localdate().strftime("%Y%m%d")
        rand_part = uuid.uuid4().hex[:6].upper()
        return f"KD-{date_part}-{rand_part}"

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self.generate_order_number()
        if self.billing_same_as_shipping:
            self.billing_full_name = self.shipping_full_name
            self.billing_address_line_1 = self.shipping_address_line_1
            self.billing_city = self.shipping_city
            self.billing_state = self.shipping_state
            self.billing_pincode = self.shipping_pincode
            self.billing_country = self.shipping_country
        super().save(*args, **kwargs)

    @property
    def can_cancel(self):
        return self.status in {"PENDING", "PAYMENT_PENDING", "CONFIRMED", "PROCESSING", "PACKED"}

    def __str__(self):
        return f"{self.order_number} ({self.get_status_display()})"


class OrderItem(TimeStampedModel):
    """Immutable snapshot of purchased product variant and pricing at order time."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        related_name="order_items",
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.SET_NULL,
        null=True,
        related_name="order_items",
    )
    product_name = models.CharField(max_length=220)
    variant_label = models.CharField(max_length=120)
    sku = models.CharField(max_length=80)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    unit_cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"{self.order.order_number} · {self.product_name} × {self.quantity}"


class OrderStatusHistory(TimeStampedModel):
    """Chronological timeline of order status transitions."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="status_history"
    )
    status = models.CharField(max_length=24, choices=Order.STATUS_CHOICES)
    note = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "Order status histories"

    def __str__(self):
        return f"{self.order.order_number} -> {self.status}"
