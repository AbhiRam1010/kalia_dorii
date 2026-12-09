"""Bilingual English & Odia UI dictionary for KALIA DORI."""

TRANSLATIONS = {
    "brand_tagline": {
        "en": "Rooted in Faith. Crafted in Puri.",
        "or": "ଆସ୍ଥାରେ ଅନନ୍ତ । ପୁରୀରେ ନିର୍ମିତ।",
    },
    "nav_home": {"en": "Home", "or": "ମୂଳ ପୃଷ୍ଠା"},
    "nav_shop": {"en": "Shop All", "or": "ସମସ୍ତ ସାମଗ୍ରୀ"},
    "nav_daru": {"en": "Idols", "or": "ଦାରୁ ମୂର୍ତ୍ତି"},
    "nav_craft": {"en": "HandCrafts", "or": "ହସ୍ତଶିଳ୍ପ"},
    "nav_aradhana": {"en": "Aradhana", "or": "ଆରାଧନା"},
    "nav_vastra": {"en": "Vastra", "or": "ବସ୍ତ୍ର"},
    "nav_culture": {"en": "Culturedit", "or": "କଲଚର ଏଡିଟ୍"},
    "nav_artisans": {"en": "Our Artisans", "or": "ଆମ କାରିଗର"},
    "nav_about": {"en": "Heritage", "or": "ଐତିହ୍ୟ"},
    "nav_bag": {"en": "Bag", "or": "ବ୍ୟାଗ୍"},
    "nav_account": {"en": "Account", "or": "ଆକାଉଣ୍ଟ"},
    "nav_dashboard": {"en": "Admin Studio", "or": "ଆଡମିନ୍ ଷ୍ଟୁଡିଓ"},
    "hero_explore": {"en": "Explore Collections", "or": "ସଂଗ୍ରହ ଦେଖନ୍ତୁ"},
    "hero_craft": {"en": "Discover Puri Craft", "or": "ପୁରୀ କଳା ଜାଣନ୍ତୁ"},
    "featured_collections": {"en": "The Four Collections", "or": "ଚାରିଟି ପ୍ରମୁଖ ସଂଗ୍ରହ"},
    "bestsellers": {"en": "Bestselling Creations", "or": "ସର୍ବାଧିକ ବିକ୍ରିତ"},
    "new_arrivals": {"en": "New Arrivals", "or": "ନୂତନ ଆଗମନ"},
    "neem_spotlight": {"en": "Daru — Sacred Neem Craft", "or": "ଦାରୁ — ପବିତ୍ର ନିମ୍ବ କାଠ ଶିଳ୍ପ"},
    "culture_spotlight": {"en": "The Culture Edit — Puri Streetwear", "or": "କଲଚର ଏଡିଟ୍ — ଆଧୁନିକ ଫ୍ୟାଶନ୍"},
    "add_to_bag": {"en": "Add to Bag", "or": "ବ୍ୟାଗରେ ଯୋଗ କରନ୍ତୁ"},
    "buy_now": {"en": "Buy Now", "or": "ଏବେ କିଣନ୍ତୁ"},
    "out_of_stock": {"en": "Sold Out", "or": "ଷ୍ଟକ୍ ଶେଷ"},
    "newsletter_title": {
        "en": "Letters from the Puri Atelier",
        "or": "ପୁରୀ ଆଟେଲିୟରରୁ ବାର୍ତ୍ତା",
    },
    "subscribe": {"en": "Subscribe", "or": "ସବସ୍କ୍ରାଇବ୍ କରନ୍ତୁ"},
}


def translate_key(key, lang="en"):
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    return entry.get(lang) or entry.get("en", key)
