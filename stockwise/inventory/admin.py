from django.contrib import admin

from .models import Category, Product, StockTransaction

admin.site.register(Category)
admin.site.register(Product)


@admin.register(StockTransaction)
class StockTransactionAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'product', 'transaction_type', 'quantity', 'quantity_after', 'created_by')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('product__name', 'note')

    # History records can be viewed but not created or edited by hand
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False