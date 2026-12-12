"""Django admin registration for ProductCategory, Product, and ProductImage."""

from django.contrib import admin
from .models import Product, ProductCategory, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'is_active', 'created_at')
    list_filter = ('is_active', 'parent')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'supplier',
        'category',
        'price',
        'currency',
        'stock_quantity',
        'availability_status',
        'approval_status',
        'is_active',
    )
    list_filter = ('approval_status', 'availability_status', 'is_active', 'is_featured', 'category')
    search_fields = ('name', 'brand', 'manufacturer', 'model_number', 'supplier__business_name')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductImageInline]
