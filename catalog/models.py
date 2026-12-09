from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.urls import reverse
from django.utils.text import slugify
from core.models import TimeStampedModel


def validate_image_file(file):
    """Validate uploaded image size (<= 5MB) and extension."""
    max_size = 5 * 1024 * 1024
    if file.size > max_size:
        raise ValidationError("Image file size must not exceed 5 MB.")
    ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
    if ext not in {"jpg", "jpeg", "png", "webp"}:
        raise ValidationError("Unsupported image format. Use JPG, PNG, or WEBP.")


class Category(TimeStampedModel):
    """Primary KALIA DORI collections (DARU, ARADHANA, VASTRA, THE CULTURE EDIT)."""

    COLLECTION_CODES = [
        ("DARU", "DARU — Neem Wood Idols"),
        ("ARADHANA", "ARADHANA — Puja Essentials"),
        ("CRAFT", "CRAFT — Historical Puri HandCraft"),
        ("VASTRA", "VASTRA — Traditional Puri Clothing"),
        ("CULTURE_EDIT", "THE CULTURE EDIT — Gen-Z Fashion"),
        ("CUSTOM", "Curated Collection"),
    ]

    name = models.CharField(max_length=120, unique=True)
    name_or = models.CharField(max_length=120, blank=True, verbose_name="Name (Odia)")
    slug = models.SlugField(max_length=140, unique=True)
    code = models.CharField(max_length=20, choices=COLLECTION_CODES, default="CUSTOM")
    tagline = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    description_or = models.TextField(blank=True, verbose_name="Description (Odia)")
    image = models.ImageField(
        upload_to="categories/", blank=True, null=True, validators=[validate_image_file]
    )
    display_order = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    seo_title = models.CharField(max_length=160, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Categories"
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["is_active", "is_featured"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"{reverse('catalog:shop')}?category={self.slug}"

    def __str__(self):
        return self.name


class ProductTag(TimeStampedModel):
    """Flexible taxonomy tags for filtering and discovery."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=80, unique=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Artisan(TimeStampedModel):
    """Master craftspeople from Puri and surrounding Odisha heritage clusters."""

    name = models.CharField(max_length=150)
    village_or_town = models.CharField(max_length=150, default="Puri, Odisha")
    craft_specialty = models.CharField(max_length=180)
    years_of_experience = models.PositiveIntegerField(default=15)
    bio = models.TextField()
    bio_or = models.TextField(blank=True, verbose_name="Bio (Odia)")
    portrait = models.ImageField(
        upload_to="artisans/", blank=True, null=True, validators=[validate_image_file]
    )
    is_featured = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.craft_specialty})"


class Product(TimeStampedModel):
    """Core product entity across all four KALIA DORI collections."""

    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    artisan = models.ForeignKey(
        Artisan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    name = models.CharField(max_length=220)
    name_or = models.CharField(max_length=220, blank=True, verbose_name="Name (Odia)")
    slug = models.SlugField(max_length=240, unique=True)
    sku = models.CharField(max_length=64, unique=True)
    short_description = models.CharField(max_length=320, blank=True)
    description = models.TextField()
    description_or = models.TextField(blank=True, verbose_name="Description (Odia)")
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    discount_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    purchase_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    material = models.CharField(max_length=150, blank=True)
    weight_grams = models.PositiveIntegerField(default=500)
    dimensions = models.CharField(
        max_length=120, blank=True, help_text="e.g., 24 x 18 x 12 cm"
    )
    tags = models.ManyToManyField(ProductTag, blank=True, related_name="products")
    fit_type = models.CharField(
        max_length=60,
        blank=True,
        help_text="Applicable to apparel e.g. Oversized, Regular Fit, Traditional Drape",
    )
    is_featured = models.BooleanField(default=False)
    is_bestseller = models.BooleanField(default=False)
    is_new_arrival = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    view_count = models.PositiveIntegerField(default=0)
    sales_count = models.PositiveIntegerField(default=0)
    shipping_info = models.TextField(
        blank=True,
        default="Dispatched within 48 hours from our Puri atelier in protective heritage packaging.",
    )
    return_policy_note = models.TextField(
        blank=True,
        default="Eligible for 7-day easy return or exchange in unused condition with original tags and packaging.",
    )
    seo_title = models.CharField(max_length=160, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["sku"]),
            models.Index(fields=["is_active", "is_featured"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["-sales_count"]),
        ]

    def clean(self):
        if self.discount_price and self.discount_price >= self.base_price:
            raise ValidationError("Discount price must be strictly lower than base price.")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:product_detail", kwargs={"slug": self.slug})

    @property
    def effective_price(self):
        if self.discount_price and self.discount_price < self.base_price:
            return self.discount_price
        return self.base_price

    @property
    def discount_percentage(self):
        if self.discount_price and self.discount_price < self.base_price:
            return int(
                ((self.base_price - self.discount_price) / self.base_price) * 100
            )
        return 0

    @property
    def total_stock(self):
        agg = self.variants.filter(is_active=True).aggregate(
            total=Sum("stock_quantity"), reserved=Sum("reserved_quantity")
        )
        total = agg["total"] or 0
        reserved = agg["reserved"] or 0
        return max(0, total - reserved)

    @property
    def in_stock(self):
        return self.total_stock > 0

    @property
    def primary_image(self):
        img = self.images.filter(is_primary=True).first()
        return img or self.images.first()

    @property
    def is_neem_idol(self):
        return self.category.code == "DARU" or hasattr(self, "neem_detail")

    @property
    def gross_margin_amount(self):
        return self.effective_price - self.purchase_cost

    @property
    def gross_margin_percent(self):
        if self.effective_price <= 0:
            return Decimal("0.00")
        return ((self.effective_price - self.purchase_cost) / self.effective_price * 100).quantize(
            Decimal("0.01")
        )

    def __str__(self):
        return f"{self.name} ({self.sku})"


class NeemIdolDetail(TimeStampedModel):
    """Specialized authenticity, provenance, and care metadata for DARU neem wood idols."""

    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, related_name="neem_detail"
    )
    wood_type = models.CharField(
        max_length=160, default="Seasoned Pure Neem Wood (Azadirachta indica)"
    )
    artisan_info = models.TextField(
        help_text="Details of the Puri master carver and carving lineage."
    )
    is_handmade = models.BooleanField(default=True)
    idol_height_inches = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("9.00")
    )
    set_configuration = models.CharField(
        max_length=150,
        default="Single Idol / Sacred Trio Option",
        help_text="e.g., Jagannath Only, or Jagannath, Balabhadra & Subhadra Set",
    )
    wood_provenance = models.TextField(
        help_text="Ethical sourcing and wood seasoning provenance. Note: Independently crafted by Puri artisans; not an official temple-issued item."
    )
    provenance_certificate_code = models.CharField(max_length=80, blank=True)
    care_instructions = models.TextField(
        default="Keep away from direct moisture and harsh sunlight. Dust gently with a dry soft cotton cloth and apply pure sesame or sandalwood oil lightly once every few months."
    )
    customization_available = models.BooleanField(default=True)
    customization_note = models.CharField(
        max_length=255,
        blank=True,
        default="Custom engraving on the pedestal and luxury gift box available on request.",
    )

    class Meta:
        verbose_name = "Neem Wood Idol Detail"
        verbose_name_plural = "Neem Wood Idol Details"

    def __str__(self):
        return f"Daru Provenance: {self.product.name}"


class ProductImage(TimeStampedModel):
    """Multiple high-resolution gallery images per product."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(
        upload_to="products/", validators=[validate_image_file]
    )
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-is_primary", "display_order", "id"]

    def save(self, *args, **kwargs):
        if not self.alt_text and self.product_id:
            self.alt_text = self.product.name
        super().save(*args, **kwargs)
        if self.is_primary:
            ProductImage.objects.filter(product=self.product).exclude(pk=self.pk).update(
                is_primary=False
            )

    def __str__(self):
        return f"Image for {self.product.name}"


class ProductVariant(TimeStampedModel):
    """Sellable SKU variant tracking size, colour, pricing overrides, and stock."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variants"
    )
    sku = models.CharField(max_length=80, unique=True)
    size = models.CharField(max_length=60, default="Standard")
    colour = models.CharField(max_length=60, default="Natural")
    colour_hex = models.CharField(max_length=7, default="#1C1917")
    price_override = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    discount_price_override = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    purchase_cost_override = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    weight_grams_override = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "size", "colour"],
                name="unique_product_size_colour",
            ),
            models.CheckConstraint(
                condition=models.Q(stock_quantity__gte=0),
                name="variant_stock_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_quantity__gte=0),
                name="variant_reserved_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["sku"]),
            models.Index(fields=["product", "is_active"]),
        ]

    @property
    def available_stock(self):
        return max(0, self.stock_quantity - self.reserved_quantity)

    @property
    def is_out_of_stock(self):
        return self.available_stock <= 0

    @property
    def is_low_stock(self):
        return 0 < self.available_stock <= self.low_stock_threshold

    @property
    def regular_price(self):
        if self.price_override is not None:
            return self.price_override
        return self.product.base_price

    @property
    def effective_price(self):
        if self.discount_price_override is not None:
            return self.discount_price_override
        if self.price_override is not None:
            return self.price_override
        return self.product.effective_price

    @property
    def purchase_cost(self):
        if self.purchase_cost_override is not None:
            return self.purchase_cost_override
        return self.product.purchase_cost

    @property
    def gross_margin_amount(self):
        return self.effective_price - self.purchase_cost

    @property
    def gross_margin_percent(self):
        if self.effective_price <= 0:
            return Decimal("0.00")
        return ((self.effective_price - self.purchase_cost) / self.effective_price * 100).quantize(
            Decimal("0.01")
        )

    @property
    def weight_grams(self):
        return self.weight_grams_override or self.product.weight_grams

    @property
    def label(self):
        parts = []
        if self.size and self.size != "Standard":
            parts.append(self.size)
        if self.colour and self.colour != "Natural":
            parts.append(self.colour)
        return " / ".join(parts) if parts else f"{self.size} · {self.colour}"

    def __str__(self):
        return f"{self.product.name} [{self.size} / {self.colour}] ({self.sku})"


class ProductReview(TimeStampedModel):
    """Customer product reviews."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="reviews"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews",
    )
    author_name = models.CharField(max_length=120)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=160)
    comment = models.TextField()
    is_verified_purchase = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rating}★ on {self.product.name} by {self.author_name}"


class WishlistItem(TimeStampedModel):
    """Customer saved wishlist products."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist_items",
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="wishlisted_by"
    )
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"], name="unique_user_wishlist_product"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} ♥ {self.product.name}"
