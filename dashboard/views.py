import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from accounts.models import User
from catalog.models import Category, NeemIdolDetail, Product, ProductImage, ProductVariant
from inventory.models import LowStockAlert, StockMovement
from inventory.services import InsufficientStockError, adjust_variant_stock, restock_cancelled_or_returned
from orders.emails import send_order_status_email
from orders.models import Order, OrderItem, OrderStatusHistory
from promotions.models import Coupon, HeroBanner, NewsletterSubscriber
from shipping.models import Shipment

staff_required = user_passes_test(lambda u: u.is_authenticated and u.is_staff, login_url="/accounts/login/")


@staff_required
def overview(request):
    now = timezone.localtime()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    valid_orders = Order.objects.exclude(status__in=["CANCELLED", "REFUNDED"])
    total_sales = valid_orders.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    today_sales = (
        valid_orders.filter(created_at__gte=today_start).aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )
    monthly_sales = (
        valid_orders.filter(created_at__gte=month_start).aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )

    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(
        status__in=["PENDING", "PAYMENT_PENDING", "CONFIRMED", "PROCESSING", "PACKED"]
    ).count()
    delivered_orders = Order.objects.filter(status="DELIVERED").count()
    total_customers = User.objects.filter(is_staff=False).count()

    bestselling_products = Product.objects.filter(is_active=True).order_by("-sales_count")[:5]
    low_stock_variants = (
        ProductVariant.objects.filter(is_active=True, product__is_active=True)
        .select_related("product")
        .annotate(avail=F("stock_quantity") - F("reserved_quantity"))
        .filter(avail__lte=F("low_stock_threshold"))
        .order_by("avail")[:8]
    )

    # 30-day revenue chart
    thirty_days_ago = now - timedelta(days=29)
    daily_qs = (
        valid_orders.filter(created_at__gte=thirty_days_ago)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(revenue=Sum("total_amount"))
        .order_by("day")
    )
    chart_labels = [row["day"].strftime("%d %b") for row in daily_qs]
    chart_values = [float(row["revenue"] or 0) for row in daily_qs]

    # Category-wise sales
    category_sales = (
        OrderItem.objects.filter(order__in=valid_orders, product__isnull=False)
        .values("product__category__name")
        .annotate(revenue=Sum("line_total"), units=Sum("quantity"))
        .order_by("-revenue")
    )

    recent_orders = Order.objects.select_related("user").order_by("-created_at")[:8]

    return render(
        request,
        "dashboard/overview.html",
        {
            "total_sales": total_sales,
            "today_sales": today_sales,
            "monthly_sales": monthly_sales,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "delivered_orders": delivered_orders,
            "total_customers": total_customers,
            "bestselling_products": bestselling_products,
            "low_stock_variants": low_stock_variants,
            "chart_labels_json": json.dumps(chart_labels),
            "chart_values_json": json.dumps(chart_values),
            "category_sales": category_sales,
            "recent_orders": recent_orders,
        },
    )


@staff_required
def product_list(request):
    q = (request.GET.get("q") or "").strip()
    products = Product.objects.select_related("category").prefetch_related("variants", "images")
    if q:
        products = products.filter(Q(name__icontains=q) | Q(sku__icontains=q))
    return render(request, "dashboard/products.html", {"products": products, "q": q})


@staff_required
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    categories = Category.objects.all().order_by("display_order")

    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        sku = (request.POST.get("sku") or "").strip()
        category_id = request.POST.get("category")
        base_price = request.POST.get("base_price") or "0"
        discount_price = request.POST.get("discount_price") or ""
        purchase_cost = request.POST.get("purchase_cost") or "0"
        description = (request.POST.get("description") or "").strip()
        short_description = (request.POST.get("short_description") or "").strip()
        material = (request.POST.get("material") or "").strip()
        is_featured = request.POST.get("is_featured") == "on"
        is_bestseller = request.POST.get("is_bestseller") == "on"
        is_new_arrival = request.POST.get("is_new_arrival") == "on"
        is_active = request.POST.get("is_active") == "on"

        if not name or not sku or not category_id:
            messages.error(request, "Name, SKU, and Category are required.")
        else:
            category = get_object_or_404(Category, pk=category_id)
            if product is None:
                product = Product(slug=slugify(name))
            product.name = name
            product.name_or = (request.POST.get("name_or") or "").strip()
            product.sku = sku
            product.category = category
            product.base_price = Decimal(base_price)
            product.discount_price = Decimal(discount_price) if discount_price else None
            product.purchase_cost = Decimal(purchase_cost)
            product.short_description = short_description
            product.description = description
            product.material = material
            product.is_featured = is_featured
            product.is_bestseller = is_bestseller
            product.is_new_arrival = is_new_arrival
            product.is_active = is_active
            product.save()

            # Handle uploaded images
            for idx, img_file in enumerate(request.FILES.getlist("images")):
                ProductImage.objects.create(
                    product=product,
                    image=img_file,
                    is_primary=(idx == 0 and not product.images.exists()),
                )

            # Handle Neem Wood Idol details if DARU
            if category.code == "DARU":
                wood_type = (request.POST.get("wood_type") or "Pure Aged Neem Wood").strip()
                artisan_info = (request.POST.get("artisan_info") or "Hand-carved in Puri").strip()
                wood_provenance = (request.POST.get("wood_provenance") or "Ethically sourced aged neem timber.").strip()
                idol_height = request.POST.get("idol_height_inches") or "9.0"
                NeemIdolDetail.objects.update_or_create(
                    product=product,
                    defaults={
                        "wood_type": wood_type,
                        "artisan_info": artisan_info,
                        "wood_provenance": wood_provenance,
                        "idol_height_inches": Decimal(idol_height),
                        "is_handmade": True,
                    },
                )

            # Optional quick variant creation
            v_sku = (request.POST.get("new_variant_sku") or "").strip()
            if v_sku:
                ProductVariant.objects.get_or_create(
                    sku=v_sku,
                    defaults={
                        "product": product,
                        "size": (request.POST.get("new_variant_size") or "Standard").strip(),
                        "colour": (request.POST.get("new_variant_colour") or "Natural").strip(),
                        "stock_quantity": int(request.POST.get("new_variant_stock") or 0),
                    },
                )

            messages.success(request, f"Saved product '{product.name}'.")
            return redirect("dashboard:product_edit", pk=product.pk)

    return render(
        request,
        "dashboard/product_form.html",
        {
            "product": product,
            "categories": categories,
            "neem_detail": getattr(product, "neem_detail", None) if product else None,
        },
    )


@staff_required
@require_POST
def product_archive(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active"])
    state = "activated" if product.is_active else "archived"
    messages.info(request, f"Product '{product.name}' {state}.")
    return redirect("dashboard:products")


@staff_required
def order_list(request):
    status_filter = (request.GET.get("status") or "").strip()
    q = (request.GET.get("q") or "").strip()
    orders = Order.objects.select_related("user").order_by("-created_at")
    if status_filter:
        orders = orders.filter(status=status_filter)
    if q:
        orders = orders.filter(
            Q(order_number__icontains=q)
            | Q(shipping_full_name__icontains=q)
            | Q(shipping_email__icontains=q)
        )
    return render(
        request,
        "dashboard/orders.html",
        {
            "orders": orders[:100],
            "status_choices": Order.STATUS_CHOICES,
            "status_filter": status_filter,
            "q": q,
        },
    )


@staff_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "status_history", "transactions"),
        order_number=order_number,
    )
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_status":
            new_status = request.POST.get("status")
            note = (request.POST.get("note") or "").strip()
            if new_status in dict(Order.STATUS_CHOICES):
                with transaction.atomic():
                    if new_status in {"CANCELLED", "RETURNED", "REFUNDED"} and order.status not in {"CANCELLED", "RETURNED", "REFUNDED"}:
                        restock_cancelled_or_returned(order, reason=note or f"Admin marked {new_status}", user=request.user)
                    order.status = new_status
                    if new_status == "REFUNDED":
                        order.payment_status = "REFUNDED"
                        order.refund_amount = order.total_amount
                        order.refund_reason = note or "Processed by admin"
                    order.save()
                    OrderStatusHistory.objects.create(
                        order=order, status=new_status, note=note, changed_by=request.user
                    )
                send_order_status_email(order, note=note)
                messages.success(request, f"Order updated to {order.get_status_display()}.")
        elif action == "update_shipment":
            carrier = (request.POST.get("carrier_name") or "Delhivery Heritage Express").strip()
            tracking = (request.POST.get("tracking_number") or "").strip()
            Shipment.objects.update_or_create(
                order=order,
                defaults={
                    "carrier_name": carrier,
                    "tracking_number": tracking,
                    "shipped_at": timezone.now(),
                },
            )
            messages.success(request, "Tracking details saved.")
        return redirect("dashboard:order_detail", order_number=order.order_number)

    return render(
        request,
        "dashboard/order_detail.html",
        {"order": order, "status_choices": Order.STATUS_CHOICES},
    )


@staff_required
def inventory_view(request):
    if request.method == "POST":
        variant_id = request.POST.get("variant_id")
        delta = request.POST.get("delta") or "0"
        movement_type = request.POST.get("movement_type") or "ADJUSTMENT"
        note = (request.POST.get("note") or "").strip()
        try:
            adjust_variant_stock(
                variant_id=int(variant_id),
                delta=int(delta),
                movement_type=movement_type,
                note=note or "Admin studio adjustment",
                user=request.user,
            )
            messages.success(request, "Inventory updated.")
        except (InsufficientStockError, ValueError) as exc:
            messages.error(request, str(exc))
        return redirect("dashboard:inventory")

    variants = ProductVariant.objects.select_related("product", "product__category").order_by("stock_quantity")
    movements = StockMovement.objects.select_related("variant", "variant__product", "created_by")[:25]
    alerts = LowStockAlert.objects.filter(is_resolved=False).select_related("variant", "variant__product")
    return render(
        request,
        "dashboard/inventory.html",
        {"variants": variants, "movements": movements, "alerts": alerts},
    )


@staff_required
def customers_view(request):
    customers = (
        User.objects.filter(is_staff=False)
        .annotate(order_count=Count("orders"), total_spent=Sum("orders__total_amount"))
        .order_by("-date_joined")[:100]
    )
    return render(request, "dashboard/customers.html", {"customers": customers})


@staff_required
def promotions_view(request):
    if request.method == "POST":
        code = (request.POST.get("code") or "").strip().upper()
        discount_type = request.POST.get("discount_type", "PERCENT")
        discount_value = request.POST.get("discount_value") or "10"
        min_order = request.POST.get("min_order_amount") or "0"
        if code:
            try:
                Coupon.objects.create(
                    code=code,
                    discount_type=discount_type,
                    discount_value=Decimal(discount_value),
                    min_order_amount=Decimal(min_order),
                )
                messages.success(request, f"Coupon {code} created.")
            except (InvalidOperation, Exception) as exc:
                messages.error(request, f"Could not create coupon: {exc}")
        return redirect("dashboard:promotions")

    coupons = Coupon.objects.all()
    banners = HeroBanner.objects.all()
    subscribers = NewsletterSubscriber.objects.filter(is_active=True)[:50]
    return render(
        request,
        "dashboard/promotions.html",
        {"coupons": coupons, "banners": banners, "subscribers": subscribers},
    )
