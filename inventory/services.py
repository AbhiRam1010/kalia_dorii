import logging
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from catalog.models import Product, ProductVariant
from inventory.models import LowStockAlert, StockMovement

logger = logging.getLogger("inventory")


class InsufficientStockError(Exception):
    """Raised when requested quantity exceeds available variant stock."""


def _sync_low_stock_alert(variant):
    """Create or resolve LowStockAlert based on variant's current available stock."""
    avail = variant.available_stock
    if avail <= variant.low_stock_threshold:
        exists = LowStockAlert.objects.filter(
            variant=variant, is_resolved=False
        ).exists()
        if not exists:
            LowStockAlert.objects.create(
                variant=variant,
                stock_at_alert=avail,
                threshold=variant.low_stock_threshold,
            )
    else:
        LowStockAlert.objects.filter(variant=variant, is_resolved=False).update(
            is_resolved=True, resolved_at=timezone.now()
        )


@transaction.atomic
def reserve_stock_for_order(order, items_qty, user=None):
    """
    Atomically reserve stock for an order during checkout using row-level locks.
    items_qty: iterable of (variant_id, quantity)
    """
    qty_map = {}
    for variant_id, qty in items_qty:
        qty_map[variant_id] = qty_map.get(variant_id, 0) + int(qty)

    variant_ids = sorted(qty_map.keys())
    variants = {
        v.id: v
        for v in ProductVariant.objects.select_for_update()
        .select_related("product")
        .filter(id__in=variant_ids)
        .order_by("id")
    }

    for vid in variant_ids:
        variant = variants.get(vid)
        req_qty = qty_map[vid]
        if variant is None or not variant.is_active:
            raise InsufficientStockError("One of the selected items is no longer available.")
        if variant.available_stock < req_qty:
            raise InsufficientStockError(
                f"Only {variant.available_stock} unit(s) available for "
                f"{variant.product.name} ({variant.label})."
            )

    for vid in variant_ids:
        variant = variants[vid]
        req_qty = qty_map[vid]
        reserved_before = variant.reserved_quantity
        variant.reserved_quantity = reserved_before + req_qty
        variant.save(update_fields=["reserved_quantity", "updated_at"])

        StockMovement.objects.create(
            variant=variant,
            movement_type="RESERVE",
            quantity_change=0,
            stock_before=variant.stock_quantity,
            stock_after=variant.stock_quantity,
            reserved_before=reserved_before,
            reserved_after=variant.reserved_quantity,
            reference_type="Order",
            reference_id=order.order_number,
            unit_cost=variant.purchase_cost,
            note=f"Reserved {req_qty} unit(s) at checkout",
            created_by=user,
        )
        _sync_low_stock_alert(variant)

    order.stock_reserved = True
    order.save(update_fields=["stock_reserved", "updated_at"])
    logger.info("Reserved stock for order %s", order.order_number)


@transaction.atomic
def commit_reserved_stock(order, user=None):
    """
    Finalize stock deduction once payment is verified (or COD order placed).
    Idempotent: safe against duplicate calls.
    """
    from orders.models import Order

    locked_order = Order.objects.select_for_update().get(pk=order.pk)
    if locked_order.stock_committed:
        return

    items = list(locked_order.items.select_related("variant", "product"))
    variant_ids = sorted([item.variant_id for item in items if item.variant_id])
    variants = {
        v.id: v
        for v in ProductVariant.objects.select_for_update()
        .filter(id__in=variant_ids)
        .order_by("id")
    }

    for item in items:
        variant = variants.get(item.variant_id)
        if variant is None:
            continue
        stock_before = variant.stock_quantity
        reserved_before = variant.reserved_quantity

        if locked_order.stock_reserved:
            variant.reserved_quantity = max(0, reserved_before - item.quantity)
        if stock_before < item.quantity:
            raise InsufficientStockError(
                f"Insufficient stock to commit for {item.product_name}."
            )
        variant.stock_quantity = stock_before - item.quantity
        variant.save(update_fields=["stock_quantity", "reserved_quantity", "updated_at"])

        StockMovement.objects.create(
            variant=variant,
            movement_type="SALE",
            quantity_change=-item.quantity,
            stock_before=stock_before,
            stock_after=variant.stock_quantity,
            reserved_before=reserved_before,
            reserved_after=variant.reserved_quantity,
            reference_type="Order",
            reference_id=locked_order.order_number,
            unit_cost=variant.purchase_cost,
            note=f"Committed sale for order {locked_order.order_number}",
            created_by=user,
        )
        _sync_low_stock_alert(variant)

        if item.product_id:
            Product.objects.filter(pk=item.product_id).update(
                sales_count=F("sales_count") + item.quantity
            )

    locked_order.stock_committed = True
    locked_order.stock_reserved = False
    locked_order.save(update_fields=["stock_committed", "stock_reserved", "updated_at"])
    logger.info("Committed stock for order %s", locked_order.order_number)


@transaction.atomic
def release_reserved_stock(order, reason="Payment failed or expired", user=None):
    """Release reserved stock back to available inventory when payment fails or expires."""
    from orders.models import Order

    locked_order = Order.objects.select_for_update().get(pk=order.pk)
    if not locked_order.stock_reserved or locked_order.stock_committed:
        return

    items = list(locked_order.items.all())
    variant_ids = sorted([item.variant_id for item in items if item.variant_id])
    variants = {
        v.id: v
        for v in ProductVariant.objects.select_for_update()
        .filter(id__in=variant_ids)
        .order_by("id")
    }

    for item in items:
        variant = variants.get(item.variant_id)
        if variant is None:
            continue
        reserved_before = variant.reserved_quantity
        variant.reserved_quantity = max(0, reserved_before - item.quantity)
        variant.save(update_fields=["reserved_quantity", "updated_at"])

        StockMovement.objects.create(
            variant=variant,
            movement_type="RELEASE",
            quantity_change=0,
            stock_before=variant.stock_quantity,
            stock_after=variant.stock_quantity,
            reserved_before=reserved_before,
            reserved_after=variant.reserved_quantity,
            reference_type="Order",
            reference_id=locked_order.order_number,
            note=reason[:250],
            created_by=user,
        )
        _sync_low_stock_alert(variant)

    locked_order.stock_reserved = False
    locked_order.save(update_fields=["stock_reserved", "updated_at"])
    logger.info("Released reserved stock for order %s: %s", locked_order.order_number, reason)


@transaction.atomic
def restock_cancelled_or_returned(order, reason="Order cancelled", user=None):
    """Restock committed items or release reserved items upon cancellation/return."""
    from orders.models import Order

    locked_order = Order.objects.select_for_update().get(pk=order.pk)
    if locked_order.stock_reserved and not locked_order.stock_committed:
        release_reserved_stock(locked_order, reason=reason, user=user)
        return
    if not locked_order.stock_committed:
        return

    items = list(locked_order.items.all())
    variant_ids = sorted([item.variant_id for item in items if item.variant_id])
    variants = {
        v.id: v
        for v in ProductVariant.objects.select_for_update()
        .filter(id__in=variant_ids)
        .order_by("id")
    }

    for item in items:
        variant = variants.get(item.variant_id)
        if variant is None:
            continue
        stock_before = variant.stock_quantity
        variant.stock_quantity = stock_before + item.quantity
        variant.save(update_fields=["stock_quantity", "updated_at"])

        StockMovement.objects.create(
            variant=variant,
            movement_type="CANCEL_RETURN",
            quantity_change=item.quantity,
            stock_before=stock_before,
            stock_after=variant.stock_quantity,
            reserved_before=variant.reserved_quantity,
            reserved_after=variant.reserved_quantity,
            reference_type="Order",
            reference_id=locked_order.order_number,
            unit_cost=variant.purchase_cost,
            note=reason[:250],
            created_by=user,
        )
        _sync_low_stock_alert(variant)

        if item.product_id:
            Product.objects.filter(pk=item.product_id, sales_count__gte=item.quantity).update(
                sales_count=F("sales_count") - item.quantity
            )

    locked_order.stock_committed = False
    locked_order.save(update_fields=["stock_committed", "updated_at"])
    logger.info("Restocked cancelled/returned order %s", locked_order.order_number)


@transaction.atomic
def adjust_variant_stock(
    variant_id, delta, movement_type="ADJUSTMENT", note="", user=None, unit_cost=None
):
    """Manual admin stock adjustment with immutable movement record."""
    variant = ProductVariant.objects.select_for_update().get(pk=variant_id)
    stock_before = variant.stock_quantity
    new_stock = stock_before + int(delta)
    if new_stock < variant.reserved_quantity:
        raise InsufficientStockError(
            f"Cannot reduce stock below currently reserved quantity ({variant.reserved_quantity})."
        )
    if new_stock < 0:
        raise InsufficientStockError("Stock quantity cannot be negative.")

    variant.stock_quantity = new_stock
    if unit_cost is not None:
        variant.purchase_cost_override = unit_cost
        variant.save(update_fields=["stock_quantity", "purchase_cost_override", "updated_at"])
    else:
        variant.save(update_fields=["stock_quantity", "updated_at"])

    StockMovement.objects.create(
        variant=variant,
        movement_type=movement_type,
        quantity_change=int(delta),
        stock_before=stock_before,
        stock_after=variant.stock_quantity,
        reserved_before=variant.reserved_quantity,
        reserved_after=variant.reserved_quantity,
        reference_type="AdminAdjustment",
        reference_id=str(variant.sku),
        unit_cost=unit_cost if unit_cost is not None else variant.purchase_cost,
        note=note[:250],
        created_by=user,
    )
    _sync_low_stock_alert(variant)
    return variant
