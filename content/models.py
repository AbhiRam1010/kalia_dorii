from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify
from core.models import TimeStampedModel


class Testimonial(TimeStampedModel):
    """Customer testimonials displayed on the homepage."""

    customer_name = models.CharField(max_length=120)
    location = models.CharField(max_length=120, default="India")
    quote = models.TextField()
    quote_or = models.TextField(blank=True)
    rating = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    product_purchased = models.CharField(max_length=160, blank=True)
    is_featured = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self):
        return f"{self.customer_name} ({self.location})"


class CraftStory(TimeStampedModel):
    """Editorial stories celebrating Puri artisans and heritage craftsmanship."""

    title = models.CharField(max_length=200)
    title_or = models.CharField(max_length=200, blank=True)
    slug = models.SlugField(max_length=220, unique=True)
    category_label = models.CharField(max_length=80, default="Puri Heritage")
    subtitle = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    body_or = models.TextField(blank=True)
    image = models.ImageField(upload_to="stories/", blank=True, null=True)
    is_published = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name_plural = "Craft Stories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class InstagramPost(TimeStampedModel):
    """Curated Instagram feed showcase cards."""

    caption = models.CharField(max_length=220)
    image = models.ImageField(upload_to="instagram/", blank=True, null=True)
    post_url = models.URLField(default="https://www.instagram.com/kaliadori.puri/")
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self):
        return self.caption[:60]


class FAQItem(TimeStampedModel):
    """Frequently Asked Questions across craft, shipping, and orders."""

    CATEGORY_CHOICES = [
        ("CRAFT", "Craft & Provenance"),
        ("ORDERS", "Orders & Payments"),
        ("SHIPPING", "Shipping & Returns"),
        ("APPAREL", "Vastra & Culture Edit Sizing"),
    ]

    question = models.CharField(max_length=255)
    question_or = models.CharField(max_length=255, blank=True)
    answer = models.TextField()
    answer_or = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="CRAFT")
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "FAQ Item"
        verbose_name_plural = "FAQ Items"

    def __str__(self):
        return self.question
