from decimal import Decimal
from django.db import transaction
from cart.models import Cart, CartItem
from core.models import SiteConfiguration
from shipping.services import calculate_shipping


def _ensure_session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def get_or_create_cart(request, create=True):
    """Return user's persistent cart or guest session cart."""
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if cart is None and create:
            cart = Cart.objects.create(user=request.user)
        return cart

    session_key = request.session.session_key
    if not session_key:
        if not create:
            return None
        session_key = _ensure_session_key(request)

    cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if cart is None and create:
        cart = Cart.objects.create(session_key=session_key)
    return cart


@transaction.atomic
def merge_session_cart_into_user(request, user):
    """Merge guest session bag items into the authenticated user's persistent cart."""
    session_key = request.session.session_key
    if not session_key:
        return
    guest_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if not guest_cart:
        return

    user_cart, _ = Cart.objects.get_or_create(user=user)
    for guest_item in guest_cart.items.select_related("variant"):
        existing = CartItem.objects.filter(cart=user_cart, variant=guest_item.variant).first()
        max_avail = guest_item.variant.available_stock
        if existing:
            new_qty = min(existing.quantity + guest_item.quantity, max(1, max_avail))
            existing.quantity = new_qty
            existing.save(update_fields=["quantity", "updated_at"])
        else:
            if max_avail > 0:
                CartItem.objects.create(
                    cart=user_cart,
                    variant=guest_item.variant,
                    quantity=min(guest_item.quantity, max_avail),
                )
    if guest_cart.coupon and not user_cart.coupon:
        user_cart.coupon = guest_cart.coupon
        user_cart.save(update_fields=["coupon", "updated_at"])
    guest_cart.delete()


def compute_cart_totals(cart, state="", pincode="", payment_method="RAZORPAY"):
    """Compute subtotal, coupon discount, shipping, COD charge, and grand total."""
    if cart is None:
        return {
            "items": [],
            "item_count": 0,
            "subtotal": Decimal("0.00"),
            "discount_amount": Decimal("0.00"),
            "coupon": None,
            "coupon_message": "",
            "shipping_charge": Decimal("0.00"),
            "cod_charge": Decimal("0.00"),
            "total_amount": Decimal("0.00"),
            "shipping_info": calculate_shipping(Decimal("0.00")),
        }

    items = list(
        cart.items.select_related(
            "variant", "variant__product", "variant__product__category"
        ).prefetch_related("variant__product__images")
    )
    item_count = sum(i.quantity for i in items)
    subtotal = sum((i.line_total for i in items), Decimal("0.00"))

    discount_amount = Decimal("0.00")
    coupon_message = ""
    active_coupon = cart.coupon
    if active_coupon:
        is_valid, msg, disc = active_coupon.validate_for_cart(subtotal, items)
        if is_valid:
            discount_amount = disc
            coupon_message = msg
        else:
            cart.coupon = None
            cart.save(update_fields=["coupon", "updated_at"])
            active_coupon = None
            coupon_message = msg

    net_after_discount = max(Decimal("0.00"), subtotal - discount_amount)
    shipping_info = calculate_shipping(net_after_discount, state=state, pincode=pincode)
    shipping_charge = shipping_info["shipping_charge"] if items else Decimal("0.00")

    config = SiteConfiguration.get_active()
    cod_charge = Decimal("0.00")
    if payment_method == "COD" and items and config.cod_enabled:
        cod_charge = config.cod_fee

    total_amount = (net_after_discount + shipping_charge + cod_charge).quantize(
        Decimal("0.01")
    )

    return {
        "items": items,
        "item_count": item_count,
        "subtotal": subtotal.quantize(Decimal("0.01")),
        "discount_amount": discount_amount.quantize(Decimal("0.01")),
        "coupon": active_coupon,
        "coupon_message": coupon_message,
        "shipping_charge": shipping_charge.quantize(Decimal("0.01")),
        "cod_charge": cod_charge.quantize(Decimal("0.01")),
        "total_amount": total_amount,
        "shipping_info": shipping_info,
    }


def get_cart_summary_for_request(request):
    cart = get_or_create_cart(request, create=False)
    if cart is None:
        return {"item_count": 0, "subtotal": Decimal("0.00")}
    items = list(cart.items.select_related("variant", "variant__product"))
    return {
        "item_count": sum(i.quantity for i in items),
        "subtotal": sum((i.line_total for i in items), Decimal("0.00")),
    }
