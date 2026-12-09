from rest_framework import serializers
from catalog.models import Category, NeemIdolDetail, Product, ProductImage, ProductVariant


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "name_or", "slug", "code", "tagline"]


class ProductVariantSerializer(serializers.ModelSerializer):
    available_stock = serializers.IntegerField(read_only=True)
    effective_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "size",
            "colour",
            "colour_hex",
            "effective_price",
            "available_stock",
            "is_active",
        ]


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "alt_text", "is_primary"]


class NeemIdolDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = NeemIdolDetail
        fields = [
            "wood_type",
            "artisan_info",
            "is_handmade",
            "idol_height_inches",
            "set_configuration",
            "wood_provenance",
            "care_instructions",
            "customization_available",
        ]


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    neem_detail = NeemIdolDetailSerializer(read_only=True)
    effective_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "name_or",
            "slug",
            "sku",
            "category",
            "short_description",
            "description",
            "base_price",
            "discount_price",
            "effective_price",
            "material",
            "weight_grams",
            "dimensions",
            "is_featured",
            "is_bestseller",
            "is_new_arrival",
            "images",
            "variants",
            "neem_detail",
        ]
