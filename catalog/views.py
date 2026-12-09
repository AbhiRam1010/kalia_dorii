import json
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Case, DecimalField, F, Q, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework import generics
from catalog.models import Category, Product, ProductReview, ProductVariant, WishlistItem
from catalog.serializers import ProductSerializer
from orders.models import OrderItem


def shop(request):
    """Filterable, searchable, sortable, paginated catalogue page."""
    products = (
        Product.objects.filter(is_active=True)
        .select_related("category", "artisan")
        .prefetch_related("images", "variants", "tags")
        .annotate(
            sort_price=Case(
                When(discount_price__isnull=False, then=F("discount_price")),
                default=F("base_price"),
                output_field=DecimalField(max_digits=10, decimal_places=2),
            )
        )
    )

    category_slug = (request.GET.get("category") or "").strip()
    search_query = (request.GET.get("q") or "").strip()
    size_filter = (request.GET.get("size") or "").strip()
    colour_filter = (request.GET.get("colour") or "").strip()
    min_price = (request.GET.get("min_price") or "").strip()
    max_price = (request.GET.get("max_price") or "").strip()
    sort_by = (request.GET.get("sort") or "newest").strip()

    active_category = None
    if category_slug:
        active_category = Category.objects.filter(slug=category_slug, is_active=True).first()
        if active_category:
            products = products.filter(category=active_category)

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(name_or__icontains=search_query)
            | Q(short_description__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(sku__icontains=search_query)
            | Q(material__icontains=search_query)
            | Q(tags__name__icontains=search_query)
        )

    if size_filter:
        products = products.filter(
            variants__size__iexact=size_filter, variants__is_active=True
        )
    if colour_filter:
        products = products.filter(
            variants__colour__iexact=colour_filter, variants__is_active=True
        )

    if min_price:
        try:
            products = products.filter(sort_price__gte=Decimal(min_price))
        except InvalidOperation:
            pass
    if max_price:
        try:
            products = products.filter(sort_price__lte=Decimal(max_price))
        except InvalidOperation:
            pass

    products = products.distinct()

    if sort_by == "price_asc":
        products = products.order_by("sort_price", "-created_at")
    elif sort_by == "price_desc":
        products = products.order_by("-sort_price", "-created_at")
    elif sort_by == "popular":
        products = products.order_by("-sales_count", "-view_count", "-created_at")
    else:
        products = products.order_by("-created_at")

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    categories = Category.objects.filter(is_active=True).order_by("display_order")
    available_sizes = (
        ProductVariant.objects.filter(is_active=True, product__is_active=True)
        .values_list("size", flat=True)
        .distinct()
        .order_by("size")
    )
    available_colours = (
        ProductVariant.objects.filter(is_active=True, product__is_active=True)
        .values_list("colour", flat=True)
        .distinct()
        .order_by("colour")
    )

    return render(
        request,
        "catalog/shop.html",
        {
            "page_obj": page_obj,
            "products": page_obj.object_list,
            "categories": categories,
            "active_category": active_category,
            "available_sizes": available_sizes,
            "available_colours": available_colours,
            "filters": {
                "category": category_slug,
                "q": search_query,
                "size": size_filter,
                "colour": colour_filter,
                "min_price": min_price,
                "max_price": max_price,
                "sort": sort_by,
            },
        },
    )


def product_detail(request, slug):
    """Product detail view with variant selector, zoom gallery, Daru provenance, and reviews."""
    product = get_object_or_404(
        Product.objects.select_related("category", "artisan").prefetch_related(
            "images", "variants", "tags"
        ),
        slug=slug,
        is_active=True,
    )

    if request.method == "POST" and request.POST.get("action") == "submit_review":
        if not request.user.is_authenticated:
            messages.error(request, "Please sign in to submit a product review.")
            return redirect("accounts:login")
        try:
            rating = int(request.POST.get("rating", 5))
        except ValueError:
            rating = 5
        rating = max(1, min(5, rating))
        title = (request.POST.get("title") or "").strip()
        comment = (request.POST.get("comment") or "").strip()
        if title and comment:
            verified = OrderItem.objects.filter(
                order__user=request.user,
                product=product,
                order__status__in=["CONFIRMED", "PROCESSING", "PACKED", "SHIPPED", "OUT_FOR_DELIVERY", "DELIVERED"],
            ).exists()
            ProductReview.objects.create(
                product=product,
                user=request.user,
                author_name=request.user.get_full_name() or request.user.username,
                rating=rating,
                title=title,
                comment=comment,
                is_verified_purchase=verified,
                is_approved=True,
            )
            messages.success(request, "Thank you for sharing your review.")
        else:
            messages.error(request, "Please include both a headline and review text.")
        return redirect(product.get_absolute_url())

    Product.objects.filter(pk=product.pk).update(view_count=F("view_count") + 1)

    variants = list(product.variants.filter(is_active=True).order_by("id"))
    variants_payload = [
        {
            "id": v.id,
            "sku": v.sku,
            "size": v.size,
            "colour": v.colour,
            "colour_hex": v.colour_hex,
            "effective_price": float(v.effective_price),
            "regular_price": float(v.regular_price),
            "available_stock": v.available_stock,
            "is_low_stock": v.is_low_stock,
            "label": v.label,
        }
        for v in variants
    ]
    default_variant = next((v for v in variants if v.available_stock > 0), variants[0] if variants else None)

    related_products = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)
        .prefetch_related("images", "variants")[:4]
    )
    reviews = product.reviews.filter(is_approved=True)
    neem_detail = getattr(product, "neem_detail", None)

    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = WishlistItem.objects.filter(user=request.user, product=product).exists()

    return render(
        request,
        "catalog/product_detail.html",
        {
            "product": product,
            "images": product.images.all(),
            "variants": variants,
            "default_variant": default_variant,
            "variants_json": json.dumps(variants_payload),
            "related_products": related_products,
            "reviews": reviews,
            "neem_detail": neem_detail,
            "in_wishlist": in_wishlist,
        },
    )


@require_POST
def toggle_wishlist(request):
    """Toggle product in authenticated user's wishlist."""
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.content_type == "application/json"
    if not request.user.is_authenticated:
        if is_ajax:
            return JsonResponse(
                {"success": False, "message": "Please sign in to save items."},
                status=401,
            )
        return redirect("accounts:login")

    if request.content_type == "application/json":
        try:
            body = json.loads(request.body.decode("utf-8"))
            product_id = body.get("product_id")
        except (ValueError, UnicodeDecodeError):
            product_id = None
    else:
        product_id = request.POST.get("product_id")

    product = get_object_or_404(Product, pk=product_id, is_active=True)
    existing = WishlistItem.objects.filter(user=request.user, product=product).first()
    if existing:
        existing.delete()
        in_wishlist = False
        msg = f"Removed {product.name} from wishlist."
    else:
        WishlistItem.objects.create(user=request.user, product=product)
        in_wishlist = True
        msg = f"Saved {product.name} to wishlist."

    wishlist_count = WishlistItem.objects.filter(user=request.user).count()
    if is_ajax:
        return JsonResponse(
            {
                "success": True,
                "in_wishlist": in_wishlist,
                "wishlist_count": wishlist_count,
                "message": msg,
            }
        )
    messages.success(request, msg)
    return redirect(product.get_absolute_url())


class ProductListAPIView(generics.ListAPIView):
    queryset = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("variants", "images")
    )
    serializer_class = ProductSerializer


class ProductDetailAPIView(generics.RetrieveAPIView):
    queryset = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("variants", "images")
    )
    serializer_class = ProductSerializer
    lookup_field = "slug"
