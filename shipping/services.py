from decimal import Decimal
from core.models import SiteConfiguration
from shipping.models import ShippingZone


def calculate_shipping(subtotal, state="", pincode="", country="India"):
    """Calculate shipping fee and estimated delivery window."""
    subtotal = Decimal(subtotal or 0)
    if subtotal <= 0:
        return {
            "shipping_charge": Decimal("0.00"),
            "free_shipping_threshold": Decimal("2499.00"),
            "amount_to_free_shipping": Decimal("2499.00"),
            "is_free": True,
            "estimated_days": "3–6 business days",
            "zone_name": "Standard India",
        }

    config = SiteConfiguration.get_active()
    state_clean = (state or "").strip().lower()
    pincode_clean = (pincode or "").strip()

    # Check configured zones first
    matched_zone = None
    for zone in ShippingZone.objects.filter(is_active=True):
        zone_states = [s.strip().lower() for s in zone.states.split(",") if s.strip()]
        if state_clean and state_clean in zone_states:
            matched_zone = zone
            break
    if matched_zone is None:
        matched_zone = ShippingZone.objects.filter(
            is_active=True, states__iexact="ALL"
        ).first()

    if matched_zone:
        threshold = matched_zone.free_shipping_threshold
        base_rate = matched_zone.base_rate
        est = f"{matched_zone.estimated_days_min}–{matched_zone.estimated_days_max} business days"
        zone_name = matched_zone.name
    else:
        threshold = config.free_shipping_threshold
        is_odisha = state_clean == "odisha" or pincode_clean.startswith("75") or pincode_clean.startswith("76") or pincode_clean.startswith("77")
        base_rate = config.odisha_shipping_fee if is_odisha else config.standard_shipping_fee
        est = "2–3 business days" if is_odisha else "4–7 business days"
        zone_name = "Odisha Priority" if is_odisha else "Pan-India Heritage"

    threshold = Decimal(str(threshold))
    base_rate = Decimal(str(base_rate))
    is_free = subtotal >= threshold
    charge = Decimal("0.00") if is_free else base_rate
    remaining = max(Decimal("0.00"), threshold - subtotal)

    return {
        "shipping_charge": charge,
        "free_shipping_threshold": threshold,
        "amount_to_free_shipping": remaining,
        "is_free": is_free,
        "estimated_days": est,
        "zone_name": zone_name,
    }
