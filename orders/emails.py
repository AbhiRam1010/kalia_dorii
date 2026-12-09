import logging
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("orders")


def send_order_confirmation_email(order):
    """Send order confirmation email to customer."""
    subject = f"KALIA DORI — Order Confirmed ({order.order_number})"
    lines = [
        f"Namaste {order.shipping_full_name},",
        "",
        f"Thank you for your order with KALIA DORI ({order.order_number}).",
        f"Order Status: {order.get_status_display()}",
        f"Payment: {order.get_payment_method_display()} ({order.get_payment_status_display()})",
        f"Total Amount: INR {order.total_amount:,.2f}",
        "",
        "Items:",
    ]
    for item in order.items.all():
        lines.append(f" - {item.product_name} ({item.variant_label}) × {item.quantity} = INR {item.line_total:,.2f}")
    lines.extend(
        [
            "",
            f"Shipping to: {order.shipping_address_line_1}, {order.shipping_city}, {order.shipping_state} - {order.shipping_pincode}",
            "",
            "Warm regards,",
            "KALIA DORI · Puri, Odisha",
        ]
    )
    try:
        send_mail(
            subject,
            "\n".join(lines),
            settings.DEFAULT_FROM_EMAIL,
            [order.shipping_email],
            fail_silently=True,
        )
    except Exception as exc:
        logger.warning("Failed sending confirmation email for %s: %s", order.order_number, exc)


def send_order_status_email(order, note=""):
    """Notify customer when order status changes."""
    subject = f"KALIA DORI — Order {order.order_number} is now {order.get_status_display()}"
    body = (
        f"Namaste {order.shipping_full_name},\n\n"
        f"Your KALIA DORI order {order.order_number} has been updated to: {order.get_status_display()}.\n"
    )
    if note:
        body += f"Note: {note}\n"
    if hasattr(order, "shipment") and order.shipment.tracking_number:
        body += f"Tracking Number: {order.shipment.tracking_number} ({order.shipment.carrier_name})\n"
    body += "\nWarm regards,\nKALIA DORI · Puri, Odisha"
    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [order.shipping_email],
            fail_silently=True,
        )
    except Exception as exc:
        logger.warning("Failed sending status email for %s: %s", order.order_number, exc)
