from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model providing audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SiteConfiguration(TimeStampedModel):
    """Singleton-style configuration for KALIA DORI storefront and operations."""

    brand_name = models.CharField(max_length=120, default="KALIA DORI")
    tagline_en = models.CharField(
        max_length=200,
        default="Rooted in Faith. Crafted in Puri.",
    )
    tagline_or = models.CharField(
        max_length=200,
        default="ଆସ୍ଥାରେ ମୂଳ। ପୁରୀରେ ନିର୍ମିତ।",
    )
    support_email = models.EmailField(default="care@kaliadori.com")
    support_phone = models.CharField(max_length=20, default="+91 94370 01122")
    whatsapp_number = models.CharField(max_length=20, default="919437001122")
    instagram_handle = models.CharField(max_length=80, default="@kaliadori.puri")
    atelier_address = models.TextField(
        default="Heritage Craft Atelier, Grand Road Corridor, Puri, Odisha 752001, India"
    )
    gstin = models.CharField(max_length=20, blank=True, default="21AABCK0000A1Z5")
    free_shipping_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=2499.00
    )
    standard_shipping_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=149.00
    )
    odisha_shipping_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=79.00
    )
    cod_enabled = models.BooleanField(default=True)
    cod_fee = models.DecimalField(max_digits=10, decimal_places=2, default=49.00)
    cod_max_order_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=15000.00
    )
    announcement_bar_en = models.CharField(
        max_length=255,
        default="Complimentary insured shipping across India on orders above ₹2,499 · Handcrafted in Puri, Odisha",
    )
    announcement_bar_or = models.CharField(
        max_length=255,
        default="₹୨,୪୯୯ ରୁ ଅଧିକ ଅର୍ଡରରେ ମାଗଣା ଶିପିଂ · ପୁରୀ, ଓଡ଼ିଶାରେ ହସ୍ତନିର୍ମିତ",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Site Configuration"
        verbose_name_plural = "Site Configurations"

    def __str__(self):
        return f"{self.brand_name} Config"

    @classmethod
    def get_active(cls):
        obj = cls.objects.filter(is_active=True).first()
        if obj is None:
            obj = cls.objects.create()
        return obj


class ContactMessage(TimeStampedModel):
    """Customer inquiries submitted from the Contact page."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)
    admin_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} — {self.name}"
