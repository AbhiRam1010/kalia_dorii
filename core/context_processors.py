from django.conf import settings
from catalog.models import Category, WishlistItem
from cart.services import get_cart_summary_for_request
from core.models import SiteConfiguration


def site_context(request):
    """Global storefront context across all templates."""
    site_config = SiteConfiguration.get_active()
    lang = getattr(request, "kd_language", "en")
    cart_summary = get_cart_summary_for_request(request)

    wishlist_count = 0
    wishlist_product_ids = set()
    if getattr(request, "user", None) and request.user.is_authenticated:
        wishlist_qs = WishlistItem.objects.filter(user=request.user).values_list(
            "product_id", flat=True
        )
        wishlist_product_ids = set(wishlist_qs)
        wishlist_count = len(wishlist_product_ids)

    nav_categories = Category.objects.filter(is_active=True).order_by("display_order")[:6]

    return {
        "site_config": site_config,
        "kd_lang": lang,
        "nav_categories": nav_categories,
        "cart_item_count": cart_summary["item_count"],
        "wishlist_count": wishlist_count,
        "wishlist_product_ids": wishlist_product_ids,
        "GOOGLE_ANALYTICS_ID": settings.GOOGLE_ANALYTICS_ID,
        "META_PIXEL_ID": settings.META_PIXEL_ID,
        "WHATSAPP_NUMBER": site_config.whatsapp_number or settings.WHATSAPP_NUMBER,
        "INSTAGRAM_HANDLE": site_config.instagram_handle or settings.INSTAGRAM_HANDLE,
        "SITE_URL": settings.SITE_URL,
    }
