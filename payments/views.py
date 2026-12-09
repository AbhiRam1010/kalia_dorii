import json
import logging
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit
from cart.models import Cart
from inventory.services import commit_reserved_stock, release_reserved_stock
from orders.emails import send_order_confirmation_email
from orders.models import Order, OrderStatusHistory
from payments.models import PaymentTransaction, WebhookEvent
from payments.services import (
    mark_transaction_captured,
    verify_razorpay_signature,
    verify_webhook_signature,
)

logger = logging.getLogger("payments")


@require_POST
@ratelimit(key="ip", rate="30/m", method="POST", block=True)
def razorpay_verify(request):
    """Backend-only Razorpay signature verification with idempotency and row locks."""
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"success": False, "message": "Invalid JSON payload."}, status=400)

    rzp_order_id = payload.get("razorpay_order_id", "").strip()
    rzp_payment_id = payload.get("razorpay_payment_id", "").strip()
    rzp_signature = payload.get("razorpay_signature", "").strip()
    order_number = payload.get("order_number", "").strip()

    if not verify_razorpay_signature(rzp_order_id, rzp_payment_id, rzp_signature):
        logger.warning("Invalid Razorpay signature for order %s", order_number)
        return JsonResponse(
            {"success": False, "message": "Payment signature verification failed."},
            status=400,
        )

    with transaction.atomic():
        tx = (
            PaymentTransaction.objects.select_for_update()
            .select_related("order")
            .filter(razorpay_order_id=rzp_order_id)
            .first()
        )
        if not tx:
            return JsonResponse({"success": False, "message": "Transaction not found."}, status=404)

        order = Order.objects.select_for_update().get(pk=tx.order_id)

        # Prevent duplicate payment processing
        if tx.status == "CAPTURED" or order.payment_status == "PAID":
            return JsonResponse(
                {
                    "success": True,
                    "message": "Payment already verified.",
                    "redirect_url": f"/orders/confirmation/{order.order_number}/",
                }
            )

        mark_transaction_captured(
            tx,
            payment_id=rzp_payment_id,
            signature=rzp_signature,
            method_detail=payload.get("method", "razorpay"),
            raw=payload,
        )
        commit_reserved_stock(order, user=order.user)

        order.payment_status = "PAID"
        order.status = "CONFIRMED"
        order.save(update_fields=["payment_status", "status", "updated_at"])

        OrderStatusHistory.objects.create(
            order=order,
            status="CONFIRMED",
            note=f"Razorpay payment verified ({rzp_payment_id}).",
            changed_by=order.user,
        )

        # Clear user's cart if present
        if order.user_id:
            Cart.objects.filter(user_id=order.user_id).delete()
        elif request.session.session_key:
            Cart.objects.filter(session_key=request.session.session_key, user__isnull=True).delete()

    send_order_confirmation_email(order)
    return JsonResponse(
        {
            "success": True,
            "message": "Payment verified successfully.",
            "redirect_url": f"/orders/confirmation/{order.order_number}/",
        }
    )


@require_POST
def razorpay_failed(request):
    """Handle failed/cancelled Razorpay payment and release reserved stock."""
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {}

    rzp_order_id = payload.get("razorpay_order_id", "")
    reason = payload.get("reason", "Payment cancelled or failed by customer.")

    with transaction.atomic():
        tx = (
            PaymentTransaction.objects.select_for_update()
            .select_related("order")
            .filter(razorpay_order_id=rzp_order_id)
            .first()
        )
        if tx and tx.status not in {"CAPTURED", "REFUNDED"}:
            tx.status = "FAILED"
            tx.error_message = reason
            tx.raw_response = payload
            tx.save()

            order = Order.objects.select_for_update().get(pk=tx.order_id)
            if order.payment_status != "PAID":
                order.payment_status = "FAILED"
                order.status = "PAYMENT_PENDING"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                release_reserved_stock(order, reason=reason)
                OrderStatusHistory.objects.create(
                    order=order,
                    status="PAYMENT_PENDING",
                    note=f"Payment failed/cancelled: {reason}",
                )

    return JsonResponse({"success": True, "message": "Stock released."})


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """Reconcile Razorpay webhook events idempotently."""
    signature = request.headers.get("X-Razorpay-Signature", "")
    raw_body = request.body
    if not verify_webhook_signature(raw_body, signature):
        return HttpResponse("Invalid signature", status=400)

    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return HttpResponse("Invalid JSON", status=400)

    event_id = request.headers.get("X-Razorpay-Event-Id") or data.get("id") or ""
    event_type = data.get("event", "")
    payment_entity = data.get("payload", {}).get("payment", {}).get("entity", {})
    rzp_order_id = payment_entity.get("order_id", "")
    rzp_payment_id = payment_entity.get("id", "")

    if event_id and WebhookEvent.objects.filter(event_id=event_id, processed=True).exists():
        return HttpResponse("Already processed", status=200)

    event_obj, _ = WebhookEvent.objects.get_or_create(
        event_id=event_id or f"{event_type}_{rzp_payment_id}",
        defaults={
            "event_type": event_type,
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": rzp_payment_id,
            "payload": data,
        },
    )

    with transaction.atomic():
        tx = (
            PaymentTransaction.objects.select_for_update()
            .select_related("order")
            .filter(razorpay_order_id=rzp_order_id)
            .first()
        )
        if tx:
            order = Order.objects.select_for_update().get(pk=tx.order_id)
            if event_type == "payment.captured" and order.payment_status != "PAID":
                mark_transaction_captured(
                    tx,
                    payment_id=rzp_payment_id,
                    method_detail=payment_entity.get("method", "razorpay"),
                    raw=data,
                )
                commit_reserved_stock(order, user=order.user)
                order.payment_status = "PAID"
                order.status = "CONFIRMED"
                order.save(update_fields=["payment_status", "status", "updated_at"])
                OrderStatusHistory.objects.create(
                    order=order,
                    status="CONFIRMED",
                    note=f"Confirmed via Razorpay webhook ({rzp_payment_id}).",
                )
                send_order_confirmation_email(order)
            elif event_type == "payment.failed" and order.payment_status != "PAID":
                tx.status = "FAILED"
                tx.error_message = payment_entity.get("error_description", "Webhook payment failed")
                tx.save()
                order.payment_status = "FAILED"
                order.save(update_fields=["payment_status", "updated_at"])
                release_reserved_stock(order, reason="Razorpay webhook payment.failed")

        event_obj.processed = True
        event_obj.save(update_fields=["processed"])

    return HttpResponse("OK", status=200)
