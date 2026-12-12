"""Forms for supplier business profile management."""

from django import forms
from .models import SupplierProfile


class SupplierProfileForm(forms.ModelForm):
    """Form allowing suppliers to update their company profile."""

    class Meta:
        model = SupplierProfile
        fields = (
            'business_name',
            'registration_number',
            'contact_person',
            'email',
            'phone_number',
            'location',
            'address',
            'description',
            'logo',
            'registration_certificate',
        )
        widgets = {
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'registration_number': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'registration_certificate': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }
