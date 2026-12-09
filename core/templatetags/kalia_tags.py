from django import template
from core.i18n import translate_key

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, key):
    """Translate a UI key using the active kd_lang ('en' or 'or')."""
    lang = context.get("kd_lang", "en")
    return translate_key(key, lang=lang)


@register.simple_tag(takes_context=True)
def bi(context, en_val, or_val=""):
    """Return Odia text when kd_lang=='or' and Odia text is populated, else English."""
    lang = context.get("kd_lang", "en")
    if lang == "or" and or_val:
        return or_val
    return en_val


@register.filter
def inr(value):
    """Format decimal/int amount in Indian Rupee format (₹1,23,456)."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "₹0"
    is_neg = amount < 0
    amount = abs(amount)
    whole = int(round(amount))
    s = str(whole)
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        formatted = ",".join(reversed(parts)) + "," + last3
    return f"-₹{formatted}" if is_neg else f"₹{formatted}"


@register.filter
def get_item(mapping, key):
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None
