from django.contrib import admin
from orders.models import Order, OrderItem, OrderStatusHistory
from payments.models import PaymentTransaction, WebhookEvent
from promotions.models import Coupon, HeroBanner, NewsletterSubscriber
from shipping.models import Shipment, ShippingZone
from content.models import CraftStory, FAQItem, InstagramPost, Testimonial


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "variant_label", "sku", "unit_price", "quantity", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "shipping_full_name", "status", "payment_method", "payment_status", "total_amount", "created_at")
    list_filter = ("status", "payment_status", "payment_method")
    search_fields = ("order_number", "shipping_full_name", "shipping_email")
    inlines = [OrderItemInline]


admin.site.register(OrderStatusHistory)
admin.site.register(PaymentTransaction)
admin.site.register(WebhookEvent)
admin.site.register(Coupon)
admin.site.register(HeroBanner)
admin.site.register(NewsletterSubscriber)
admin.site.register(ShippingZone)
admin.site.register(Shipment)
admin.site.register(Testimonial)
admin.site.register(CraftStory)
admin.site.register(InstagramPost)
admin.site.register(FAQItem)
