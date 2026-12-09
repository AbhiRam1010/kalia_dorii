import hashlib
import hmac
import logging
from decimal import Decimal
import razorpay
from django.conf import settings
from django.utils import timezone
from payments.models import PaymentTransaction

logger = logging.getLogger("payments")


def get_razorpay_client():
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def is_demo_razorpay_keys():
    return settings.RAZORPAY_KEY_ID in {"", "rzp_test_demo_key"}


def create_razorpay_order(order):
    """Create a Razorpay order and local PaymentTransaction record."""
    amount_paise = int((order.total_amount * Decimal("100")).quantize(Decimal("1")))
    existing = PaymentTransaction.objects.filter(
        order=order, gateway="RAZORPAY", status="CREATED"
    ).first()
    if existing and existing.razorpay_order_id:
        return existing

    if is_demo_razorpay_keys():
        # Local test-mode fallback when live Razorpay test credentials are not yet set in .env
        rzp_order_id = f"order_test_{order.order_number}"
        raw = {"id": rzp_order_id, "amount": amount_paise, "currency": "INR", "mode": "local_test"}
    else:
        client = get_razorpay_client()
        raw = client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": order.order_number,
                "notes": {"order_number": order.order_number, "brand": "KALIA DORI"},
            }
        )
        rzp_order_id = raw["id"]

    tx = PaymentTransaction.objects.create(
        order=order,
        gateway="RAZORPAY",
        razorpay_order_id=rzp_order_id,
        amount=order.total_amount,
        currency="INR",
        status="CREATED",
        idempotency_key=f"rzp_{order.order_number}_{rzp_order_id}",
        raw_response=raw,
    )
    return tx


def verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify Razorpay HMAC-SHA256 payment signature on the backend."""
    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
        return False
    payload = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    secret = settings.RAZORPAY_KEY_SECRET.encode("utf-8")
    expected = hmac.new(secret, payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, razorpay_signature)


def verify_webhook_signature(raw_body_bytes, signature_header):
    """Verify Razorpay X-Razorpay-Signature webhook header."""
    if not signature_header or not settings.RAZORPAY_WEBHOOK_SECRET:
        return False
    secret = settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8")
    expected = hmac.new(secret, raw_body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def mark_transaction_captured(tx, payment_id, signature="", method_detail="", raw=None):
    tx.razorpay_payment_id = payment_id
    if signature:
        tx.razorpay_signature = signature
    if method_detail:
        tx.method_detail = method_detail
    if raw:
        tx.raw_response = raw
    tx.status = "CAPTURED"
    tx.verified_at = timezone.now()
    tx.save()
