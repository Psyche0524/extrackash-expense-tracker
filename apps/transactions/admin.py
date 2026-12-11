from django.contrib import admin

from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['date', 'user', 'kind', 'description', 'amount', 'status']
    list_filter = ['kind', 'status', 'category']
    search_fields = ['description', 'note']

    def get_queryset(self, request):
        return Transaction.all_objects.all()  # include pending, failed and 'account opened' entries
