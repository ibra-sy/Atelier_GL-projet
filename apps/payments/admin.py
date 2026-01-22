"""
Payment admin
"""
from django.contrib import admin
from apps.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['project', 'amount', 'status', 'method', 'due_date', 'paid_at']
    list_filter = ['status', 'method']
    search_fields = ['project__name', 'description']

