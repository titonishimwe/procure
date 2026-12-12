"""Django admin registration for SupplierProfile."""

from django.contrib import admin
from .models import SupplierProfile


@admin.register(SupplierProfile)
class SupplierProfileAdmin(admin.ModelAdmin):
    list_display = (
        'business_name',
        'contact_person',
        'location',
        'verification_status',
        'is_featured',
        'created_at',
    )
    list_filter = ('verification_status', 'is_featured', 'location')
    search_fields = ('business_name', 'registration_number', 'contact_person', 'email', 'location')
    prepopulated_fields = {'slug': ('business_name',)}
