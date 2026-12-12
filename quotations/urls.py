"""URL patterns for the quotations app."""

from django.urls import path
from . import views

app_name = 'quotations'

urlpatterns = [
    # Bidder Quote Basket & Pre-Send Preview
    path('basket/', views.quote_basket_view, name='quote_basket'),
    path('basket/add/<int:product_id>/', views.quote_basket_add, name='quote_basket_add'),
    path('basket/remove/<int:product_id>/', views.quote_basket_remove, name='quote_basket_remove'),
    path('basket/clear/', views.quote_basket_clear, name='quote_basket_clear'),
    path('basket/preview/', views.quote_basket_preview, name='quote_basket_preview'),
    path('basket/preview/pdf/', views.quote_basket_preview_pdf, name='quote_basket_preview_pdf'),
    path('basket/send/', views.quote_basket_send, name='quote_basket_send'),
    # Bidder RFQ and Quotation endpoints
    path('rfq/create/', views.rfq_create, name='rfq_create'),
    path('my-rfqs/', views.bidder_rfq_list, name='bidder_rfq_list'),
    path('received/', views.bidder_quotation_list, name='bidder_quotation_list'),
    path('compare/', views.bidder_quotation_compare, name='bidder_quotation_compare'),
    # Supplier RFQ and Quotation endpoints
    path('supplier/rfqs/', views.supplier_rfq_list, name='supplier_rfq_list'),
    path('supplier/history/', views.supplier_quotation_list, name='supplier_quotation_list'),
    # Specific RFQ operations
    path('rfq/<str:reference>/', views.rfq_detail, name='rfq_detail'),
    path('rfq/<str:reference>/pdf/', views.rfq_pdf, name='rfq_pdf'),
    path('rfq/<str:reference>/cancel/', views.rfq_cancel, name='rfq_cancel'),
    path('rfq/<str:reference>/decline/', views.rfq_decline, name='rfq_decline'),
    path('rfq/<str:reference>/quote/', views.quotation_create, name='quotation_create'),
    # Specific Quotation operations
    path('<str:reference>/', views.quotation_detail, name='quotation_detail'),
    path('<str:reference>/accept/', views.quotation_accept, name='quotation_accept'),
    path('<str:reference>/decline/', views.quotation_decline, name='quotation_decline'),
    path('<str:reference>/print/', views.quotation_print, name='quotation_print'),
    path('<str:reference>/pdf/', views.quotation_pdf, name='quotation_pdf'),
]
