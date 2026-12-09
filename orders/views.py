from datetime import timedelta
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.models import Address
from cart.services import compute_cart_totals, get_or_create_cart
from core.models import SiteConfiguration
from inventory.services import (
    InsufficientStockError,
    commit_reserved_stock,
    reserve_stock_for_order,
    restock_cancelled_or_returned,
)
from orders.emails import send_order_confirmation_email, send_order_status_email
from orders.forms import CheckoutForm
from orders.invoice import generate_order_invoice_pdf
from orders.models import Order, OrderItem, OrderStatusHistory
from payments.models import PaymentTransaction
from payments.services import create_razorpay_order, is_demo_razorpay_keys


def checkout(request):
    """Guest & authenticated checkout with stock reservation, COD, and Razorpay."""
    cart = get_or_create_cart(request, create=False)
    if not cart or cart.items.count() == 0:
        messages.info(request, "Your bag is empty. Add items before checking out.")
        return redirect("cart:cart_detail")

    config = SiteConfiguration.get_active()
    default_addr = None
    initial = {}
    if request.user.is_authenticated:
        default_addr = (
            Address.objects.filter(user=request.user, is_default_shipping=True).first()
            or Address.objects.filter(user=request.user).first()
        )
        initial = {
            "shipping_full_name": default_addr.full_name if default_addr else request.user.get_full_name(),
            "shipping_email": request.user.email,
            "shipping_phone": default_addr.phone if default_addr else request.user.phone,
            "shipping_address_line_1": default_addr.address_line_1 if default_addr else "",
            "shipping_address_line_2": default_addr.address_line_2 if default_addr else "",
            "shipping_landmark": default_addr.landmark if default_addr else "",
            "shipping_city": default_addr.city if default_addr else "",
            "shipping_state": default_addr.state if default_addr else "",
            "shipping_pincode": default_addr.pincode if default_addr else "",
            "billing_same_as_shipping": True,
            "payment_method": "RAZORPAY",
        }

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            payment_method = cd["payment_method"]
            totals = compute_cart_totals(
                cart,
                state=cd["shipping_state"],
                pincode=cd["shipping_pincode"],
                payment_method=payment_method,
            )

            if payment_method == "COD" and (
                not config.cod_enabled or totals["total_amount"] > config.cod_max_order_amount
            ):
                messages.error(
                    request,
                    f"Cash on Delivery is available only up to ₹{config.cod_max_order_amount:,.0f}. Please use Razorpay.",
                )
                return render(
                    request,
                    "orders/checkout.html",
                    {"form": form, "totals": totals, "config": config},
                )

            try:
                with transaction.atomic():
                    order = Order.objects.create(
                        user=request.user if request.user.is_authenticated else None,
                        guest_email="" if request.user.is_authenticated else cd["shipping_email"],
                        status="CONFIRMED" if payment_method == "COD" else "PAYMENT_PENDING",
                        payment_method=payment_method,
                        payment_status="PENDING",
                        shipping_full_name=cd["shipping_full_name"],
                        shipping_phone=cd["shipping_phone"],
                        shipping_email=cd["shipping_email"],
                        shipping_address_line_1=cd["shipping_address_line_1"],
                        shipping_address_line_2=cd["shipping_address_line_2"],
                        shipping_landmark=cd["shipping_landmark"],
                        shipping_city=cd["shipping_city"],
                        shipping_state=cd["shipping_state"],
                        shipping_pincode=cd["shipping_pincode"],
                        billing_same_as_shipping=cd["billing_same_as_shipping"],
                        billing_full_name=cd.get("billing_full_name", ""),
                        billing_address_line_1=cd.get("billing_address_line_1", ""),
                        billing_city=cd.get("billing_city", ""),
                        billing_state=cd.get("billing_state", ""),
                        billing_pincode=cd.get("billing_pincode", ""),
                        subtotal=totals["subtotal"],
                        discount_amount=totals["discount_amount"],
                        shipping_charge=totals["shipping_charge"],
                        cod_charge=totals["cod_charge"],
                        total_amount=totals["total_amount"],
                        coupon_code=totals["coupon"].code if totals["coupon"] else "",
                        reservation_expires_at=timezone.now() + timedelta(minutes=20),
                        customer_notes=cd["customer_notes"],
                    )

                    items_qty = []
                    for item in totals["items"]:
                        OrderItem.objects.create(
                            order=order,
                            product=item.variant.product,
                            variant=item.variant,
                            product_name=item.variant.product.name,
                            variant_label=item.variant.label,
                            sku=item.variant.sku,
                            unit_price=item.unit_price,
                            unit_cost=item.variant.purchase_cost,
                            quantity=item.quantity,
                            line_total=item.line_total,
                        )
                        items_qty.append((item.variant_id, item.quantity))

                    reserve_stock_for_order(
                        order,
                        items_qty,
                        user=request.user if request.user.is_authenticated else None,
                    )

                    if totals["coupon"]:
                        from promotions.models import Coupon
                        Coupon.objects.filter(pk=totals["coupon"].pk).update(
                            used_count=F("used_count") + 1
                        )

                    if payment_method == "COD":
                        commit_reserved_stock(
                            order,
                            user=request.user if request.user.is_authenticated else None,
                        )
                        PaymentTransaction.objects.create(
                            order=order,
                            gateway="COD",
                            amount=order.total_amount,
                            method_detail="cod",
                            status="CREATED",
                        )
                        OrderStatusHistory.objects.create(
                            order=order,
                            status="CONFIRMED",
                            note="Order placed with Cash on Delivery.",
                            changed_by=request.user if request.user.is_authenticated else None,
                        )
                        cart.delete()
                    else:
                        OrderStatusHistory.objects.create(
                            order=order,
                            status="PAYMENT_PENDING",
                            note="Awaiting Razorpay payment verification.",
                            changed_by=request.user if request.user.is_authenticated else None,
                        )

                if payment_method == "COD":
                    send_order_confirmation_email(order)
                    return redirect("orders:order_confirmation", order_number=order.order_number)

                tx = create_razorpay_order(order)
                return render(
                    request,
                    "orders/payment_razorpay.html",
                    {
                        "order": order,
                        "tx": tx,
                        "razorpay_key_id": settings.RAZORPAY_KEY_ID,
                        "is_demo_mode": is_demo_razorpay_keys(),
                        "amount_paise": int(order.total_amount * 100),
                    },
                )

            except InsufficientStockError as exc:
                messages.error(request, str(exc))
                return redirect("cart:cart_detail")
    else:
        form = CheckoutForm(initial=initial)

    totals = compute_cart_totals(
        cart,
        state=initial.get("shipping_state", ""),
        pincode=initial.get("shipping_pincode", ""),
    )
    return render(
        request,
        "orders/checkout.html",
        {"form": form, "totals": totals, "config": config},
    )


def _get_accessible_order(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "status_history", "transactions"),
        order_number=order_number,
    )
    if request.user.is_authenticated and (request.user.is_staff or order.user_id == request.user.id):
        return order
    if not order.user_id:
        return order
    return get_object_or_404(Order, pk=-1)


def order_confirmation(request, order_number):
    order = _get_accessible_order(request, order_number)
    return render(request, "orders/order_confirmation.html", {"order": order})


def order_detail(request, order_number):
    order = _get_accessible_order(request, order_number)
    return render(request, "orders/order_detail.html", {"order": order})


@require_POST
def cancel_order(request, order_number):
    order = _get_accessible_order(request, order_number)
    if not order.can_cancel:
        messages.error(request, "This order can no longer be cancelled online.")
        return redirect("orders:order_detail", order_number=order.order_number)

    reason = (request.POST.get("reason") or "Cancelled by customer").strip()
    with transaction.atomic():
        restock_cancelled_or_returned(
            order,
            reason=reason,
            user=request.user if request.user.is_authenticated else None,
        )
        order.status = "CANCELLED"
        order.cancellation_reason = reason
        order.save(update_fields=["status", "cancellation_reason", "updated_at"])
        OrderStatusHistory.objects.create(
            order=order,
            status="CANCELLED",
            note=reason,
            changed_by=request.user if request.user.is_authenticated else None,
        )
    send_order_status_email(order, note=reason)
    messages.info(request, f"Order {order.order_number} has been cancelled.")
    return redirect("orders:order_detail", order_number=order.order_number)


def order_invoice(request, order_number):
    order = _get_accessible_order(request, order_number)
    pdf_bytes = generate_order_invoice_pdf(order)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{order.order_number}_invoice.pdf"'
    return response
