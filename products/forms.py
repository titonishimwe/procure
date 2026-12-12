"""Forms for product creation, editing, and category management."""

from django import forms
from config.validators import validate_image_file
from .models import Product, ProductCategory


class MultipleFileInput(forms.ClearableFileInput):
    """Widget enabling multi-file selection in Django forms."""

    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """Field validating a list of uploaded images."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultipleFileInput(attrs={'class': 'form-control', 'multiple': True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if not data:
            return []
        if isinstance(data, (list, tuple)):
            return [single_file_clean(item, initial) for item in data if item]
        return [single_file_clean(data, initial)]


class ProductForm(forms.ModelForm):
    """Supplier form to create or update a product listing."""

    additional_images = MultipleImageField(
        required=False,
        label='Additional Product Images (Optional)',
        help_text='You can upload multiple product photos (JPG, PNG, WEBP, max 5 MB each).',
    )

    class Meta:
        model = Product
        fields = (
            'name',
            'category',
            'image',
            'description',
            'brand',
            'manufacturer',
            'model_number',
            'specifications',
            'unit_of_measurement',
            'price',
            'currency',
            'stock_quantity',
            'availability_status',
            'is_active',
        )
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Portland Cement 42.5N (50kg)'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Detailed product or service overview...'}),
            'brand': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Cimerwa'}),
            'manufacturer': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Manufacturer name'}),
            'model_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'SKU / Model / Reference No.'}),
            'specifications': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Enter one specification per line, e.g.:\nStrength Class: 42.5N\nPackaging: 50 kg bag\nStandard: EN 197-1',
                }
            ),
            'unit_of_measurement': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. bag, unit, kg, piece'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'currency': forms.Select(attrs={'class': 'form-select'}),
            'stock_quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'availability_status': forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = ProductCategory.objects.filter(is_active=True).order_by('name')

    def clean_additional_images(self):
        files = self.cleaned_data.get('additional_images') or []
        for file_obj in files:
            validate_image_file(file_obj)
        return files


class ProductCategoryForm(forms.ModelForm):
    """Administrator form for creating and editing product categories."""

    class Meta:
        model = ProductCategory
        fields = ('name', 'parent', 'description', 'icon_class', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'parent': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'icon_class': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'bi-box-seam'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = ProductCategory.objects.all().order_by('name')
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields['parent'].queryset = qs
