"""Forms for RFQ submission and Supplier Quotation preparation."""

from datetime import date
from decimal import Decimal
from django import forms
from django.forms import inlineformset_factory
from products.models import Product
from .models import Quotation, QuotationItem


class RFQCreateForm(forms.Form):
    """Form enabling bidders to submit an RFQ to one or multiple suppliers."""

    products = forms.ModelMultipleChoiceField(
        queryset=Product.objects.none(),
        widget=forms.CheckboxSelectMultiple(),
        label='Select Product(s) & Supplier(s)',
        help_text='Select one or more products from one or multiple suppliers to request quotations.',
    )
    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
    )
    unit_of_measurement = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Leave blank to use each product unit'}),
    )
    additional_specifications = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Specify grade, brand preference, packaging, or technical standards...',
            }
        ),
    )
    delivery_location = forms.CharField(
        max_length=250,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City, district, or site address'}),
    )
    required_delivery_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )
    additional_instructions = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Any tender reference, payment schedule note, or delivery instructions...',
            }
        ),
    )

    def __init__(self, *args, product_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['products'].queryset = (
            product_queryset
            if product_queryset is not None
            else Product.objects.public().select_related('supplier', 'category').order_by('name')
        )

    def clean_required_delivery_date(self):
        delivery_date = self.cleaned_data['required_delivery_date']
        if delivery_date < date.today():
            raise forms.ValidationError('Required delivery date cannot be in the past.')
        return delivery_date


class QuotationForm(forms.ModelForm):
    """Header form for a supplier submitting a quotation."""

    class Meta:
        model = Quotation
        fields = (
            'currency',
            'delivery_cost',
            'tax_amount',
            'validity_days',
            'delivery_estimate',
            'terms_and_conditions',
            'attachment',
        )
        widgets = {
            'currency': forms.Select(choices=Product.Currency.choices, attrs={'class': 'form-select'}),
            'delivery_cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'tax_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'validity_days': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'delivery_estimate': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 3-5 business days'}),
            'terms_and_conditions': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Payment terms, warranty, delivery conditions...',
                }
            ),
            'attachment': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_delivery_cost(self):
        val = self.cleaned_data.get('delivery_cost')
        return val if val is not None else Decimal('0.00')

    def clean_tax_amount(self):
        val = self.cleaned_data.get('tax_amount')
        return val if val is not None else Decimal('0.00')


class QuotationItemForm(forms.ModelForm):
    """Line item pricing form inside a supplier quotation."""

    class Meta:
        model = QuotationItem
        fields = ('product', 'product_name', 'unit_of_measurement', 'quantity', 'unit_price', 'notes')
        widgets = {
            'product': forms.HiddenInput(),
            'product_name': forms.TextInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
            'unit_of_measurement': forms.TextInput(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control qty-input', 'min': '1'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control price-input', 'step': '0.01', 'min': '0'}),
            'notes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional item note'}),
        }


QuotationItemFormSet = inlineformset_factory(
    Quotation,
    QuotationItem,
    form=QuotationItemForm,
    extra=0,
    can_delete=False,
)
