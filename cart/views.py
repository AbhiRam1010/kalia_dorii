import json
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from cart.models import CartItem
from cart.services import compute_cart_totals, get_or_create_cart
from catalog.models import ProductVariant
from promotions.models import Coupon


def cart_detail(request):
    """Display shopping bag with subtotal, coupon, shipping estimate, and total."""
    cart = get_or_create_cart(request, create=False)
    state = request.GET.get("state", "")
    pincode = request.GET.get("pincode", "")
    totals = compute_cart_totals(cart, state=state, pincode=pincode)
    return render(
        request,
        "cart/cart_detail.html",
        {
            "cart": cart,
            "totals": totals,
            "state": state,
            "pincode": pincode,
        },
    )


@require_POST
def add_to_cart(request):
    """Add a product variant to cart (AJAX JSON or form POST)."""
    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.content_type == "application/json"
    )
    if request.content_type == "application/json":
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"success": False, "message": "Invalid payload."}, status=400)
        variant_id = payload.get("variant_id")
        qty_raw = payload.get("quantity", 1)
    else:
        variant_id = request.POST.get("variant_id")
        qty_raw = request.POST.get("quantity", 1)

    try:
        quantity = int(qty_raw)
    except (TypeError, ValueError):
        quantity = 1
    if quantity < 1:
        quantity = 1

    variant = get_object_or_404(
        ProductVariant.objects.select_related("product"),
        pk=variant_id,
        is_active=True,
        product__is_active=True,
    )

    cart = get_or_create_cart(request, create=True)
    existing = CartItem.objects.filter(cart=cart, variant=variant).first()
    new_qty = (existing.quantity if existing else 0) + quantity

    if variant.available_stock <= 0:
        msg = f"{variant.product.name} ({variant.label}) is currently sold out."
        if is_ajax:
            return JsonResponse({"success": False, "message": msg}, status=400)
        messages.error(request, msg)
        return redirect("cart:cart_detail")

    if new_qty > variant.available_stock:
        msg = f"Only {variant.available_stock} unit(s) available for {variant.product.name} ({variant.label})."
        if is_ajax:
            return JsonResponse({"success": False, "message": msg}, status=400)
        messages.error(request, msg)
        return redirect("cart:cart_detail")

    if existing:
        existing.quantity = new_qty
        existing.save(update_fields=["quantity", "updated_at"])
    else:
        CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)

    totals = compute_cart_totals(cart)
    msg = f"Added {variant.product.name} to your bag."
    if is_ajax:
        return JsonResponse(
            {
                "success": True,
                "message": msg,
                "item_count": totals["item_count"],
                "subtotal": float(totals["subtotal"]),
            }
        )
    messages.success(request, msg)
    return redirect("cart:cart_detail")


@require_POST
def update_cart_item(request, item_id):
    """Update item quantity or remove if <= 0."""
    cart = get_or_create_cart(request, create=False)
    if not cart:
        return redirect("cart:cart_detail")

    item = get_object_or_404(
        CartItem.objects.select_related("variant", "variant__product"),
        pk=item_id,
        cart=cart,
    )
    try:
        qty = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        qty = 1

    if qty <= 0:
        item.delete()
        messages.info(request, "Item removed from your bag.")
    elif qty > item.variant.available_stock:
        messages.error(
            request,
            f"Only {item.variant.available_stock} unit(s) available for {item.variant.product.name}.",
        )
    else:
        item.quantity = qty
        item.save(update_fields=["quantity", "updated_at"])
        messages.success(request, "Bag quantity updated.")

    return redirect("cart:cart_detail")


@require_POST
def remove_cart_item(request, item_id):
    cart = get_or_create_cart(request, create=False)
    if cart:
        CartItem.objects.filter(pk=item_id, cart=cart).delete()
        messages.info(request, "Item removed from your bag.")
    return redirect("cart:cart_detail")


@require_POST
def apply_coupon(request):
    cart = get_or_create_cart(request, create=True)
    code = (request.POST.get("code") or "").strip().upper()
    next_url = request.POST.get("next") or "cart:cart_detail"

    if not code:
        messages.error(request, "Please enter a coupon code.")
        return redirect(next_url)

    coupon = Coupon.objects.filter(code=code).first()
    if not coupon:
        messages.error(request, f"Coupon '{code}' was not found.")
        return redirect(next_url)

    items = list(cart.items.select_related("variant", "variant__product"))
    subtotal = sum((i.line_total for i in items), 0)
    is_valid, msg, _ = coupon.validate_for_cart(subtotal, items)
    if is_valid:
        cart.coupon = coupon
        cart.save(update_fields=["coupon", "updated_at"])
        messages.success(request, msg)
    else:
        messages.error(request, msg)

    return redirect(next_url)


@require_POST
def remove_coupon(request):
    cart = get_or_create_cart(request, create=False)
    next_url = request.POST.get("next") or "cart:cart_detail"
    if cart and cart.coupon_id:
        cart.coupon = None
        cart.save(update_fields=["coupon", "updated_at"])
        messages.info(request, "Coupon removed.")
    return redirect(next_url)
