"""Django admin registration for RFQ and Quotation models."""

from django.contrib import admin
from .models import Quotation, QuotationItem, RFQ, RFQItem


class RFQItemInline(admin.TabularInline):
    model = RFQItem
    extra = 0


@admin.register(RFQ)
class RFQAdmin(admin.ModelAdmin):
    list_display = ('reference_number', 'bidder', 'supplier', 'status', 'required_delivery_date', 'submitted_at')
    list_filter = ('status', 'submitted_at')
    search_fields = ('reference_number', 'batch_reference', 'bidder__email', 'supplier__business_name')
    inlines = [RFQItemInline]


class QuotationItemInline(admin.TabularInline):
    model = QuotationItem
    extra = 0


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ('reference_number', 'rfq', 'supplier', 'bidder', 'currency', 'total_amount', 'status', 'issued_at')
    list_filter = ('status', 'currency', 'issued_at')
    search_fields = ('reference_number', 'rfq__reference_number', 'supplier__business_name', 'bidder__email')
    inlines = [QuotationItemInline]
