"""URL patterns for the products app."""

from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    path('', views.product_list, name='list'),
    path('categories/', views.category_list, name='categories'),
    path('compare/', views.compare_products, name='compare'),
    path('compare/export/', views.compare_export_csv, name='compare_export'),
    path('compare/add/<int:product_id>/', views.compare_add, name='compare_add'),
    path('compare/remove/<int:product_id>/', views.compare_remove, name='compare_remove'),
    path('compare/clear/', views.compare_clear, name='compare_clear'),
    # Supplier product management
    path('manage/', views.supplier_product_list, name='supplier_list'),
    path('manage/add/', views.supplier_product_create, name='supplier_create'),
    path('manage/<int:pk>/edit/', views.supplier_product_edit, name='supplier_edit'),
    path('manage/<int:pk>/toggle/', views.supplier_product_toggle_active, name='supplier_toggle'),
    path('manage/<int:pk>/delete/', views.supplier_product_delete, name='supplier_delete'),
    # Public detail page
    path('<slug:slug>/', views.product_detail, name='detail'),
]
