"""URL patterns for Bidder, Supplier, and Admin dashboards."""

from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_index, name='index'),
    path('bidder/', views.bidder_dashboard, name='bidder'),
    path('supplier/', views.supplier_dashboard, name='supplier'),
    path('supplier/categories/', views.supplier_categories_view, name='supplier_categories'),
    # Admin platform management
    path('admin/', views.admin_dashboard, name='admin'),
    path('admin/users/', views.admin_users, name='admin_users'),
    path('admin/users/<int:pk>/toggle/', views.admin_user_toggle_active, name='admin_user_toggle'),
    path('admin/suppliers/', views.admin_suppliers, name='admin_suppliers'),
    path('admin/suppliers/<int:pk>/action/', views.admin_supplier_action, name='admin_supplier_action'),
    path('admin/bidders/', views.admin_bidders, name='admin_bidders'),
    path('admin/products/', views.admin_products, name='admin_products'),
    path('admin/products/<int:pk>/moderate/', views.admin_product_moderate, name='admin_product_moderate'),
    path('admin/categories/', views.admin_categories, name='admin_categories'),
    path('admin/categories/<int:pk>/edit/', views.admin_category_edit, name='admin_category_edit'),
    path('admin/categories/<int:pk>/toggle/', views.admin_category_toggle, name='admin_category_toggle'),
    path('admin/rfqs/', views.admin_rfqs, name='admin_rfqs'),
    path('admin/quotations/', views.admin_quotations, name='admin_quotations'),
    path('admin/reports/', views.admin_reports, name='admin_reports'),
    path('admin/settings/', views.admin_settings, name='admin_settings'),
]
