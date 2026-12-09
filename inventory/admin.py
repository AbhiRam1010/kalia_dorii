from django.contrib import admin
from inventory.models import LowStockAlert, StockMovement


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("variant", "movement_type", "quantity_change", "stock_before", "stock_after", "created_at")
    list_filter = ("movement_type",)


@admin.register(LowStockAlert)
class LowStockAlertAdmin(admin.ModelAdmin):
    list_display = ("variant", "stock_at_alert", "threshold", "is_resolved", "created_at")
