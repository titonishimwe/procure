"""Forms for user authentication, registration, and profile management."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from config.validators import validate_document_file, validate_image_file
from suppliers.models import SupplierProfile
from .models import BidderProfile, User


class EmailAuthenticationForm(forms.Form):
    """Authenticate a user via email and password."""

    email = forms.EmailField(
        label='Email Address',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@company.com', 'autofocus': True}),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Enter your password'}),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        password = cleaned_data.get('password')

        if email and password:
            email = User.objects.normalize_email(email)
            self.user_cache = authenticate(self.request, username=email, password=password)
            if self.user_cache is None:
                raise forms.ValidationError(
                    'Please enter a valid email address and password.',
                    code='invalid_login',
                )
            if not self.user_cache.is_active:
                raise forms.ValidationError('This account is inactive.', code='inactive')
        return cleaned_data

    def get_user(self):
        return self.user_cache


class BidderRegistrationForm(UserCreationForm):
    """Registration form for Bidder / Tenderer accounts."""

    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
    )
    organization_name = forms.CharField(
        max_length=200,
        required=False,
        label='Organization or Company Name (Optional)',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Company or institution name'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@organization.com'}),
    )
    phone_number = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+250 788 000 000'}),
    )
    address = forms.CharField(
        max_length=300,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Street, City, Country'}),
    )

    class Meta:
        model = User
        fields = ('full_name', 'email', 'phone_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Create a strong password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm your password'})

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data['email'])
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.clean_email()
        user.role = User.Role.BIDDER
        user.full_name = self.cleaned_data['full_name']
        user.phone_number = self.cleaned_data['phone_number']
        if commit:
            user.save()
            BidderProfile.objects.create(
                user=user,
                organization_name=self.cleaned_data.get('organization_name', ''),
                phone_number=self.cleaned_data['phone_number'],
                address=self.cleaned_data['address'],
            )
        return user


class SupplierRegistrationForm(UserCreationForm):
    """Registration form for Producer / Supplier accounts."""

    business_name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Registered business name'}),
    )
    registration_number = forms.CharField(
        max_length=100,
        required=False,
        label='Business Registration Number (Where applicable)',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. TIN / Company Reg. No.'}),
    )
    contact_person = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Primary contact person'}),
    )
    email = forms.EmailField(
        label='Business Email Address',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'sales@supplier.com'}),
    )
    phone_number = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+250 788 000 000'}),
    )
    location = forms.CharField(
        max_length=150,
        label='Business Location',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City / Region (e.g. Kigali)'}),
    )
    address = forms.CharField(
        max_length=300,
        label='Business Address',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Physical street / industrial zone'}),
    )
    description = forms.CharField(
        label='Business Description',
        widget=forms.Textarea(
            attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe the products or services you supply...'}
        ),
    )
    logo = forms.ImageField(
        required=False,
        label='Company Logo (Optional)',
        validators=[validate_image_file],
        widget=forms.ClearableFileInput(attrs={'class': 'form-control'}),
    )
    registration_certificate = forms.FileField(
        required=False,
        label='Business Registration Certificate (Optional upload)',
        validators=[validate_document_file],
        widget=forms.ClearableFileInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = User
        fields = ('email',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Create a strong password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm your password'})

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data['email'])
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.clean_email()
        user.role = User.Role.SUPPLIER
        user.full_name = self.cleaned_data['contact_person']
        user.phone_number = self.cleaned_data['phone_number']
        if commit:
            user.save()
            SupplierProfile.objects.create(
                user=user,
                business_name=self.cleaned_data['business_name'],
                registration_number=self.cleaned_data.get('registration_number', ''),
                contact_person=self.cleaned_data['contact_person'],
                email=user.email,
                phone_number=self.cleaned_data['phone_number'],
                location=self.cleaned_data['location'],
                address=self.cleaned_data['address'],
                description=self.cleaned_data['description'],
                logo=self.cleaned_data.get('logo'),
                registration_certificate=self.cleaned_data.get('registration_certificate'),
            )
        return user


class UserAccountForm(forms.ModelForm):
    """Base user account settings form."""

    class Meta:
        model = User
        fields = ('full_name', 'phone_number')
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
        }


class BidderProfileForm(forms.ModelForm):
    """Profile update form for Bidders."""

    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = BidderProfile
        fields = ('organization_name', 'phone_number', 'address')
        widgets = {
            'organization_name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user_id:
            self.fields['full_name'].initial = self.instance.user.full_name

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        if profile.user_id:
            profile.user.full_name = self.cleaned_data['full_name']
            profile.user.phone_number = self.cleaned_data['phone_number']
            if commit:
                profile.user.save(update_fields=['full_name', 'phone_number', 'updated_at'])
        if commit:
            profile.save()
        return profile
