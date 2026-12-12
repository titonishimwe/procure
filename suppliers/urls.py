"""URL patterns for the suppliers app."""

from django.urls import path
from . import views

app_name = 'suppliers'

urlpatterns = [
    path('', views.supplier_list, name='list'),
    path('profile/edit/', views.supplier_edit_profile, name='edit_profile'),
    path('<slug:slug>/', views.supplier_detail, name='detail'),
]
