from django.contrib import admin
from catalog.models import (
    Artisan,
    Category,
    NeemIdolDetail,
    Product,
    ProductImage,
    ProductReview,
    ProductTag,
    ProductVariant,
    WishlistItem,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1


class NeemIdolDetailInline(admin.StackedInline):
    model = NeemIdolDetail
    extra = 0


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "display_order", "is_featured", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "category", "base_price", "discount_price", "is_featured", "is_active")
    list_filter = ("category", "is_featured", "is_active")
    search_fields = ("name", "sku")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [NeemIdolDetailInline, ProductVariantInline, ProductImageInline]


admin.site.register(ProductTag)
admin.site.register(Artisan)
admin.site.register(ProductReview)
admin.site.register(WishlistItem)
