"""Views for supplier directory, public profile, and supplier profile editing."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from accounts.models import User
from accounts.permissions import role_required
from products.models import Product
from .forms import SupplierProfileForm
from .models import SupplierProfile


def supplier_list(request):
    """Public directory of active suppliers."""
    suppliers = (
        SupplierProfile.objects.select_related('user')
        .filter(
            user__is_active=True,
            verification_status__in=[
                SupplierProfile.VerificationStatus.VERIFIED,
                SupplierProfile.VerificationStatus.PENDING,
            ],
        )
        .annotate(
            product_count=Count(
                'products',
                filter=Q(
                    products__is_active=True,
                    products__approval_status=Product.ApprovalStatus.APPROVED,
                ),
            )
        )
    )

    q = request.GET.get('q', '').strip()
    location = request.GET.get('location', '').strip()
    verified_only = request.GET.get('verified', '').strip()

    if q:
        suppliers = suppliers.filter(
            Q(business_name__icontains=q)
            | Q(description__icontains=q)
            | Q(location__icontains=q)
        )
    if location:
        suppliers = suppliers.filter(location__icontains=location)
    if verified_only == '1':
        suppliers = suppliers.filter(verification_status=SupplierProfile.VerificationStatus.VERIFIED)

    locations = (
        SupplierProfile.objects.filter(
            user__is_active=True,
            verification_status__in=[
                SupplierProfile.VerificationStatus.VERIFIED,
                SupplierProfile.VerificationStatus.PENDING,
            ],
        )
        .values_list('location', flat=True)
        .distinct()
        .order_by('location')
    )

    paginator = Paginator(suppliers, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'suppliers/supplier_list.html',
        {
            'page_obj': page_obj,
            'locations': locations,
            'query': q,
            'selected_location': location,
            'verified_only': verified_only,
        },
    )


def supplier_detail(request, slug):
    """Public profile page of a supplier and their approved active products."""
    supplier = get_object_or_404(
        SupplierProfile.objects.select_related('user'),
        slug=slug,
    )
    # Hide deactivated/suspended suppliers from public except for admins or the owner
    is_owner = request.user.is_authenticated and request.user == supplier.user
    is_admin = request.user.is_authenticated and request.user.is_platform_admin
    if not supplier.is_operational and not (is_owner or is_admin):
        return render(request, 'suppliers/supplier_unavailable.html', {'supplier': supplier}, status=404)

    products_qs = (
        Product.objects.select_related('category')
        .filter(
            supplier=supplier,
            is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
        )
        .order_by('-created_at')
    )
    paginator = Paginator(products_qs, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'suppliers/supplier_detail.html',
        {
            'supplier': supplier,
            'page_obj': page_obj,
            'total_products': products_qs.count(),
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_edit_profile(request):
    """Allow an authenticated supplier to edit their company profile."""
    profile, _ = SupplierProfile.objects.get_or_create(
        user=request.user,
        defaults={
            'business_name': request.user.full_name,
            'contact_person': request.user.full_name,
            'email': request.user.email,
            'phone_number': request.user.phone_number or '',
            'location': '',
            'address': '',
        },
    )
    if request.method == 'POST':
        form = SupplierProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Company profile updated successfully.')
            return redirect('suppliers:edit_profile')
    else:
        form = SupplierProfileForm(instance=profile)

    return render(
        request,
        'suppliers/supplier_edit_profile.html',
        {'form': form, 'supplier': profile},
    )
