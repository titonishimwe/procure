"""Views for registration, authentication, password reset, and profile management."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from .forms import (
    BidderProfileForm,
    BidderRegistrationForm,
    EmailAuthenticationForm,
    SupplierRegistrationForm,
    UserAccountForm,
)
from .models import BidderProfile, User


def register_choice(request):
    """Account type selection page for registration."""
    if request.user.is_authenticated:
        return redirect('dashboard:index')
    return render(request, 'accounts/register_choice.html')


def register_bidder(request):
    """Register a new Bidder / Tenderer account."""
    if request.user.is_authenticated:
        return redirect('dashboard:index')
    if request.method == 'POST':
        form = BidderRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                'Welcome to Digital Procurement Ecosystem! Your Bidder account has been created.',
            )
            return redirect('dashboard:bidder')
    else:
        form = BidderRegistrationForm()
    return render(request, 'accounts/register_bidder.html', {'form': form})


def register_supplier(request):
    """Register a new Producer / Supplier account with business details."""
    if request.user.is_authenticated:
        return redirect('dashboard:index')
    if request.method == 'POST':
        form = SupplierRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                'Your Supplier account and business profile have been created! '
                'You can now add products while an administrator reviews your business verification.',
            )
            return redirect('dashboard:supplier')
    else:
        form = SupplierRegistrationForm()
    return render(request, 'accounts/register_supplier.html', {'form': form})


class CustomLoginView(LoginView):
    """Login view using email authentication."""

    template_name = 'accounts/login.html'
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f'Welcome back, {form.get_user().full_name}!')
        return super().form_valid(form)


class CustomLogoutView(LogoutView):
    """Logout view with feedback message."""

    next_page = reverse_lazy('home')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            messages.info(request, 'You have been signed out.')
        return super().dispatch(request, *args, **kwargs)


class CustomPasswordChangeView(PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('accounts:profile')

    def form_valid(self, form):
        messages.success(self.request, 'Your password has been updated successfully.')
        return super().form_valid(form)


class CustomPasswordResetView(PasswordResetView):
    template_name = 'accounts/password_reset.html'
    email_template_name = 'accounts/password_reset_email.txt'
    subject_template_name = 'accounts/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'


@login_required
def profile_view(request):
    """Profile management view tailored by user role."""
    user = request.user
    if user.is_supplier:
        return redirect('suppliers:edit_profile')

    if user.is_bidder:
        profile, _ = BidderProfile.objects.get_or_create(
            user=user,
            defaults={'phone_number': user.phone_number or '', 'address': ''},
        )
        if request.method == 'POST':
            form = BidderProfileForm(request.POST, instance=profile)
            if form.is_valid():
                form.save()
                messages.success(request, 'Your bidder profile has been updated.')
                return redirect('accounts:profile')
        else:
            form = BidderProfileForm(instance=profile)
        return render(request, 'accounts/profile.html', {'form': form, 'profile': profile})

    # Admin / Staff account settings
    if request.method == 'POST':
        form = UserAccountForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your account details have been updated.')
            return redirect('accounts:profile')
    else:
        form = UserAccountForm(instance=user)
    return render(request, 'accounts/profile.html', {'form': form})
