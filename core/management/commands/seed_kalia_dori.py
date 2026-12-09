from io import BytesIO
from decimal import Decimal
from PIL import Image, ImageDraw
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from accounts.models import User
from catalog.models import Artisan, Category, NeemIdolDetail, Product, ProductImage, ProductVariant
from content.models import CraftStory, FAQItem, InstagramPost, Testimonial
from core.models import SiteConfiguration
from promotions.models import Coupon, HeroBanner
from shipping.models import ShippingZone


def _make_editorial_image(filename, bg_hex, accent_hex, label):
    img = Image.new("RGB", (800, 1000), bg_hex)
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 760, 960], outline=accent_hex, width=4)
    draw.ellipse([300, 320, 500, 520], outline=accent_hex, width=4)
    draw.text((220, 560), f"KALIA DORI\n{label}", fill=accent_hex)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return ContentFile(buf.getvalue(), name=filename)


class Command(BaseCommand):
    help = "Seed KALIA DORI with local demo data for testing."

    def handle(self, *args, **options):
        SiteConfiguration.get_active()

        if not User.objects.filter(email="admin@kaliadori.com").exists():
            User.objects.create_superuser(
                username="admin@kaliadori.com",
                email="admin@kaliadori.com",
                password="KaliaDoriAdmin2026!",
                first_name="Atelier",
                last_name="Admin",
            )

        ShippingZone.objects.get_or_create(
            name="Odisha Priority",
            defaults={
                "states": "Odisha",
                "base_rate": Decimal("79.00"),
                "free_shipping_threshold": Decimal("2499.00"),
                "estimated_days_min": 2,
                "estimated_days_max": 3,
            },
        )
        ShippingZone.objects.get_or_create(
            name="Pan-India Heritage",
            defaults={
                "states": "ALL",
                "base_rate": Decimal("149.00"),
                "free_shipping_threshold": Decimal("2499.00"),
                "estimated_days_min": 4,
                "estimated_days_max": 7,
            },
        )

        artisan, _ = Artisan.objects.get_or_create(
            name="Mohan Maharana",
            defaults={
                "village_or_town": "Raghurajpur, Puri",
                "craft_specialty": "Seasoned Neem Wood Carving (Daru)",
                "years_of_experience": 28,
                "bio": "Third-generation Puri woodcarver specialising in hand-chiselled neem wood idols and traditional natural pigments.",
            },
        )

        cats_data = [
            ("DARU — Neem Wood Idols", "ଦାରୁ — ନିମ୍ବ କାଠ ମୂର୍ତ୍ତି", "daru", "DARU", "Hand-carved seasoned neem wood idols from Puri.", 1),
            ("ARADHANA — Puja Essentials", "ଆରାଧନା — ପୂଜା ସାମଗ୍ରୀ", "aradhana", "ARADHANA", "Pure brass bells, shankha, and ritual thalis.", 2),
            ("VASTRA — Traditional Puri Clothing", "ବସ୍ତ୍ର — ପାରମ୍ପରିକ ପୋଷାକ", "vastra", "VASTRA", "Handloom dhotis, uttariyas, and ceremony garments.", 3),
            ("THE CULTURE EDIT — Gen-Z Fashion", "କଲଚର ଏଡିଟ୍ — ଆଧୁନିକ ଫ୍ୟାଶନ୍", "the-culture-edit", "CULTURE_EDIT", "280 GSM oversized tees, hoodies, and Odia typography.", 4),
        ]
        cats = {}
        for name, name_or, slug, code, tagline, order in cats_data:
            cat, created = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "name_or": name_or,
                    "code": code,
                    "tagline": tagline,
                    "description": tagline,
                    "display_order": order,
                },
            )
            if created and not cat.image:
                cat.image.save(f"{slug}.jpg", _make_editorial_image(f"{slug}.jpg", "#241F1B", "#C99A2E", code), save=True)
            cats[code] = cat

        products_spec = [
            ("DARU", "Chaturdha Murti Seasoned Neem Wood Set", "KD-DARU-001", Decimal("6499.00"), Decimal("5899.00"), Decimal("2900.00"), True, True, "9 Inch", "Natural Neem", "#8B5A2B", 12),
            ("ARADHANA", "Kantilo Hand-Cast Brass Puja Thali & Ghanta Set", "KD-ARA-001", Decimal("2999.00"), None, Decimal("1350.00"), True, True, "Standard", "Antique Brass", "#B8860B", 20),
            ("VASTRA", "Puri Handloom Unbleached Cotton Dhoti & Uttariya", "KD-VAS-001", Decimal("2199.00"), Decimal("1899.00"), Decimal("900.00"), True, False, "Free Size", "Ivory Gold", "#FAF7F0", 25),
            ("CULTURE_EDIT", "Sankha & Chakra 280 GSM Oversized Tee", "KD-CUL-001", Decimal("1699.00"), Decimal("1499.00"), Decimal("620.00"), True, True, "L", "Charcoal Black", "#1C1917", 30),
        ]

        for code, name, sku, base_p, disc_p, cost, feat, best, sz, col, hex_c, stock in products_spec:
            prod, created = Product.objects.get_or_create(
                sku=sku,
                defaults={
                    "category": cats[code],
                    "artisan": artisan if code == "DARU" else None,
                    "name": name,
                    "short_description": f"Crafted in Puri for the {code} collection.",
                    "description": f"{name} — crafted by KALIA DORI artisans in Puri, Odisha.",
                    "base_price": base_p,
                    "discount_price": disc_p,
                    "purchase_cost": cost,
                    "is_featured": feat,
                    "is_bestseller": best,
                    "is_new_arrival": True,
                },
            )
            if created:
                img = ProductImage(product=prod, is_primary=True)
                img.image.save(f"{sku}.jpg", _make_editorial_image(f"{sku}.jpg", "#F0E8D8", "#1C1917", sku), save=True)
                ProductVariant.objects.create(
                    product=prod, sku=f"{sku}-{sz[:2].upper()}", size=sz, colour=col, colour_hex=hex_c, stock_quantity=stock
                )
                if code == "DARU":
                    NeemIdolDetail.objects.create(
                        product=prod,
                        artisan_info="Hand-carved by Mohan Maharana in Raghurajpur, Puri.",
                        wood_provenance="Seasoned pure neem timber sourced ethically; independently crafted.",
                    )

        Coupon.objects.get_or_create(
            code="PURI10",
            defaults={"discount_type": "PERCENT", "discount_value": Decimal("10.00"), "min_order_amount": Decimal("999.00")},
        )
        HeroBanner.objects.get_or_create(
            title="Rooted in Faith. Crafted in Puri.",
            defaults={"title_or": "ଆସ୍ଥାରେ ମୂଳ। ପୁରୀରେ ନିର୍ମିତ।", "cta_text": "Explore Collections", "cta_url": "/shop/"},
        )
        Testimonial.objects.get_or_create(
            customer_name="Ananya Patnaik",
            defaults={"location": "Bhubaneswar", "quote": "The neem wood carving and brass finish feel like true museum heirlooms.", "product_purchased": "Chaturdha Murti Set"},
        )
        CraftStory.objects.get_or_create(
            title="The Quiet Patience of Seasoned Neem Wood",
            defaults={"category_label": "Daru Craft", "subtitle": "Inside our Raghurajpur woodcarving guild", "body": "Every Daru piece begins with ethically sourced neem timber seasoned for months before the first chisel touches the grain."},
        )
        FAQItem.objects.get_or_create(
            question="Are KALIA DORI Daru idols handmade in Puri?",
            defaults={"answer": "Yes. Every Daru neem wood idol is hand-carved by independent master artisans in the Puri and Raghurajpur craft corridor.", "category": "CRAFT"},
        )
        InstagramPost.objects.get_or_create(
            caption="Morning light at the Puri Atelier — finishing touches on aged neem wood.",
        )

        self.stdout.write(self.style.SUCCESS("KALIA DORI demo data seeded successfully."))
