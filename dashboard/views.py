"""Views for the public homepage and Bidder, Supplier, and Admin dashboards."""

import csv
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from accounts.models import BidderProfile, User
from accounts.permissions import role_required
from notifications.models import Notification
from notifications.services import create_notification
from products.forms import ProductCategoryForm
from products.models import Product, ProductCategory
from quotations.models import Quotation, RFQ
from suppliers.models import SupplierProfile


def home_view(request):
    """Public marketplace homepage."""
    categories = (
        ProductCategory.objects.filter(is_active=True, parent__isnull=True)
        .annotate(
            product_count=Count(
                'products',
                filter=Q(
                    products__is_active=True,
                    products__approval_status=Product.ApprovalStatus.APPROVED,
                ),
            )
        )
        .order_by('name')[:12]
    )

    public_products = Product.objects.public().select_related('supplier', 'category')
    featured_products = public_products.filter(is_featured=True).order_by('-created_at')[:8]
    if not featured_products.exists():
        featured_products = public_products.order_by('-created_at')[:4]

    recent_products = public_products.order_by('-created_at')[:8]

    active_suppliers = SupplierProfile.objects.filter(
        user__is_active=True,
        verification_status__in=[
            SupplierProfile.VerificationStatus.VERIFIED,
            SupplierProfile.VerificationStatus.PENDING,
        ],
    ).annotate(
        product_count=Count(
            'products',
            filter=Q(
                products__is_active=True,
                products__approval_status=Product.ApprovalStatus.APPROVED,
            ),
        )
    )
    featured_suppliers = active_suppliers.filter(is_featured=True)[:6]
    if not featured_suppliers.exists():
        featured_suppliers = active_suppliers.order_by('-verification_status', '-created_at')[:6]

    return render(
        request,
        'home.html',
        {
            'categories': categories,
            'featured_products': featured_products,
            'recent_products': recent_products,
            'featured_suppliers': featured_suppliers,
            'stats': {
                'products_count': public_products.count(),
                'suppliers_count': active_suppliers.count(),
                'categories_count': ProductCategory.objects.filter(is_active=True).count(),
            },
        },
    )


@login_required
def dashboard_index(request):
    """Redirect authenticated user to their role-specific dashboard."""
    user = request.user
    if user.is_platform_admin:
        return redirect('dashboard:admin')
    if user.is_supplier:
        return redirect('dashboard:supplier')
    return redirect('dashboard:bidder')


@role_required(User.Role.BIDDER)
def bidder_dashboard(request):
    """Dashboard overview for Bidders / Tenderers."""
    rfqs = RFQ.objects.select_related('supplier').prefetch_related('items__product').filter(bidder=request.user)
    quotations = Quotation.objects.select_related('supplier', 'rfq').filter(bidder=request.user)

    metrics = {
        'total_rfqs': rfqs.count(),
        'pending_rfqs': rfqs.filter(status__in=[RFQ.Status.PENDING, RFQ.Status.VIEWED]).count(),
        'quotations_received': quotations.count(),
        'accepted_quotations': quotations.filter(status=Quotation.Status.ACCEPTED).count(),
    }

    return render(
        request,
        'dashboard/bidder_dashboard.html',
        {
            'metrics': metrics,
            'recent_rfqs': rfqs[:5],
            'recent_quotations': quotations[:5],
            'recent_notifications': Notification.objects.filter(recipient=request.user)[:5],
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_dashboard(request):
    """Dashboard overview for Producers / Suppliers."""
    supplier = request.user.supplier_profile
    products = Product.objects.filter(supplier=supplier)
    rfqs = RFQ.objects.select_related('bidder').prefetch_related('items__product').filter(supplier=supplier)
    quotations = Quotation.objects.select_related('rfq', 'bidder').filter(supplier=supplier)

    metrics = {
        'total_products': products.count(),
        'active_products': products.filter(is_active=True, approval_status=Product.ApprovalStatus.APPROVED).count(),
        'pending_approvals': products.filter(approval_status=Product.ApprovalStatus.PENDING).count(),
        'new_rfqs': rfqs.filter(status__in=[RFQ.Status.PENDING, RFQ.Status.VIEWED]).count(),
        'submitted_quotations': quotations.count(),
    }

    return render(
        request,
        'dashboard/supplier_dashboard.html',
        {
            'supplier': supplier,
            'metrics': metrics,
            'recent_rfqs': rfqs[:5],
            'recent_quotations': quotations[:5],
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_categories_view(request):
    """Read-only category reference list for suppliers."""
    categories = ProductCategory.objects.filter(is_active=True).select_related('parent').order_by('name')
    return render(request, 'dashboard/supplier_categories.html', {'categories': categories})


# --- Custom Admin Dashboard & Management Views ---


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    """Platform overview dashboard for administrators."""
    metrics = {
        'total_users': User.objects.count(),
        'total_bidders': User.objects.filter(role=User.Role.BIDDER).count(),
        'total_suppliers': SupplierProfile.objects.count(),
        'total_products': Product.objects.count(),
        'pending_products': Product.objects.filter(approval_status=Product.ApprovalStatus.PENDING).count(),
        'pending_suppliers': SupplierProfile.objects.filter(
            verification_status=SupplierProfile.VerificationStatus.PENDING
        ).count(),
        'total_rfqs': RFQ.objects.count(),
        'total_quotations': Quotation.objects.count(),
    }

    pending_products = (
        Product.objects.select_related('supplier', 'category')
        .filter(approval_status=Product.ApprovalStatus.PENDING)
        .order_by('-created_at')[:5]
    )
    pending_suppliers = (
        SupplierProfile.objects.select_related('user')
        .filter(verification_status=SupplierProfile.VerificationStatus.PENDING)
        .order_by('-created_at')[:5]
    )

    return render(
        request,
        'dashboard/admin_dashboard.html',
        {
            'metrics': metrics,
            'pending_products': pending_products,
            'pending_suppliers': pending_suppliers,
        },
    )


@role_required(User.Role.ADMIN)
def admin_users(request):
    """Manage platform users."""
    users = User.objects.all()
    role = request.GET.get('role', '').strip()
    q = request.GET.get('q', '').strip()
    if role:
        users = users.filter(role=role)
    if q:
        users = users.filter(Q(full_name__icontains=q) | Q(email__icontains=q))

    paginator = Paginator(users.order_by('-created_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin_users.html',
        {
            'page_obj': page_obj,
            'selected_role': role,
            'query': q,
            'role_choices': User.Role.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_user_toggle_active(request, pk):
    """Activate or deactivate a non-self user account."""
    if request.method != 'POST':
        return redirect('dashboard:admin_users')
    target_user = get_object_or_404(User, pk=pk)
    if target_user == request.user:
        messages.error(request, 'You cannot deactivate your own administrator account.')
        return redirect('dashboard:admin_users')
    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=['is_active', 'updated_at'])
    state = 'activated' if target_user.is_active else 'deactivated'
    messages.success(request, f'User {target_user.email} has been {state}.')
    return redirect('dashboard:admin_users')


@role_required(User.Role.ADMIN)
def admin_suppliers(request):
    """Manage supplier verification, suspension, deactivation, and featured flag."""
    suppliers = SupplierProfile.objects.select_related('user').annotate(product_count=Count('products'))
    status = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()
    if status:
        suppliers = suppliers.filter(verification_status=status)
    if q:
        suppliers = suppliers.filter(Q(business_name__icontains=q) | Q(location__icontains=q) | Q(email__icontains=q))

    paginator = Paginator(suppliers.order_by('-created_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin_suppliers.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'query': q,
            'status_choices': SupplierProfile.VerificationStatus.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_supplier_action(request, pk):
    """Verify, suspend, deactivate, reactivate, or toggle featured status on a supplier."""
    if request.method != 'POST':
        return redirect('dashboard:admin_suppliers')

    supplier = get_object_or_404(SupplierProfile.objects.select_related('user'), pk=pk)
    action = request.POST.get('action', '').strip()

    if action == 'verify':
        supplier.verification_status = SupplierProfile.VerificationStatus.VERIFIED
        supplier.user.is_active = True
        supplier.user.save(update_fields=['is_active', 'updated_at'])
        supplier.save(update_fields=['verification_status', 'updated_at'])
        create_notification(
            recipient=supplier.user,
            title='Supplier Account Verified',
            message=f'Congratulations! {supplier.business_name} is now verified on Digital Procurement Ecosystem.',
            notification_type=Notification.Type.SUPPLIER_VERIFIED,
            link_url=reverse('dashboard:supplier'),
            send_email=True,
        )
        messages.success(request, f'{supplier.business_name} has been verified.')
    elif action == 'suspend':
        supplier.verification_status = SupplierProfile.VerificationStatus.SUSPENDED
        supplier.save(update_fields=['verification_status', 'updated_at'])
        create_notification(
            recipient=supplier.user,
            title='Supplier Account Suspended',
            message=f'Your supplier profile ({supplier.business_name}) has been suspended by an administrator.',
            notification_type=Notification.Type.SUPPLIER_STATUS,
            link_url=reverse('dashboard:supplier'),
        )
        messages.warning(request, f'{supplier.business_name} has been suspended.')
    elif action == 'deactivate':
        supplier.verification_status = SupplierProfile.VerificationStatus.DEACTIVATED
        supplier.save(update_fields=['verification_status', 'updated_at'])
        create_notification(
            recipient=supplier.user,
            title='Supplier Account Deactivated',
            message=f'Your supplier profile ({supplier.business_name}) has been deactivated by an administrator.',
            notification_type=Notification.Type.SUPPLIER_STATUS,
            link_url=reverse('dashboard:supplier'),
        )
        messages.info(request, f'{supplier.business_name} has been deactivated.')
    elif action == 'toggle_featured':
        supplier.is_featured = not supplier.is_featured
        supplier.save(update_fields=['is_featured', 'updated_at'])
        messages.success(request, f'Featured status updated for {supplier.business_name}.')

    return redirect('dashboard:admin_suppliers')


@role_required(User.Role.ADMIN)
def admin_bidders(request):
    """Manage and inspect bidder accounts."""
    bidders = (
        User.objects.filter(role=User.Role.BIDDER)
        .select_related('bidder_profile')
        .annotate(rfq_count=Count('rfqs_submitted'))
    )
    q = request.GET.get('q', '').strip()
    if q:
        bidders = bidders.filter(
            Q(full_name__icontains=q)
            | Q(email__icontains=q)
            | Q(bidder_profile__organization_name__icontains=q)
        )
    paginator = Paginator(bidders.order_by('-created_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_bidders.html', {'page_obj': page_obj, 'query': q})


@role_required(User.Role.ADMIN)
def admin_products(request):
    """Approve, reject, feature, or inspect products."""
    products = Product.objects.select_related('supplier', 'category')
    status = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()
    if status:
        products = products.filter(approval_status=status)
    if q:
        products = products.filter(Q(name__icontains=q) | Q(supplier__business_name__icontains=q) | Q(brand__icontains=q))

    paginator = Paginator(products.order_by('-created_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin_products.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'query': q,
            'approval_choices': Product.ApprovalStatus.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_product_moderate(request, pk):
    """Approve, reject, or feature a product listing."""
    if request.method != 'POST':
        return redirect('dashboard:admin_products')
    product = get_object_or_404(Product.objects.select_related('supplier__user'), pk=pk)
    action = request.POST.get('action', '').strip()
    notes = request.POST.get('moderation_notes', '').strip()

    if action == 'approve':
        product.approval_status = Product.ApprovalStatus.APPROVED
        product.moderation_notes = notes
        product.save(update_fields=['approval_status', 'moderation_notes', 'updated_at'])
        create_notification(
            recipient=product.supplier.user,
            title=f'Product Approved: {product.name}',
            message=f'Your product "{product.name}" has been approved and is now live in the marketplace.',
            notification_type=Notification.Type.PRODUCT_APPROVED,
            link_url=product.get_absolute_url(),
            send_email=True,
        )
        messages.success(request, f'Product "{product.name}" approved.')
    elif action == 'reject':
        product.approval_status = Product.ApprovalStatus.REJECTED
        product.moderation_notes = notes or 'Please review product details and specifications.'
        product.save(update_fields=['approval_status', 'moderation_notes', 'updated_at'])
        create_notification(
            recipient=product.supplier.user,
            title=f'Product Rejected: {product.name}',
            message=f'Your product "{product.name}" was not approved. Reason: {product.moderation_notes}',
            notification_type=Notification.Type.PRODUCT_REJECTED,
            link_url=reverse('products:supplier_edit', kwargs={'pk': product.pk}),
        )
        messages.warning(request, f'Product "{product.name}" rejected.')
    elif action == 'toggle_featured':
        product.is_featured = not product.is_featured
        product.save(update_fields=['is_featured', 'updated_at'])
        messages.success(request, f'Featured status updated for "{product.name}".')

    return redirect('dashboard:admin_products')


@role_required(User.Role.ADMIN)
def admin_categories(request):
    """Create and manage product categories."""
    if request.method == 'POST':
        form = ProductCategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f'Category "{category.name}" created.')
            return redirect('dashboard:admin_categories')
    else:
        form = ProductCategoryForm()

    categories = ProductCategory.objects.select_related('parent').annotate(product_count=Count('products')).order_by('name')
    return render(
        request,
        'dashboard/admin_categories.html',
        {'categories': categories, 'form': form},
    )


@role_required(User.Role.ADMIN)
def admin_category_edit(request, pk):
    """Edit an existing product category."""
    category = get_object_or_404(ProductCategory, pk=pk)
    if request.method == 'POST':
        form = ProductCategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, f'Category "{category.name}" updated.')
            return redirect('dashboard:admin_categories')
    else:
        form = ProductCategoryForm(instance=category)

    return render(
        request,
        'dashboard/admin_category_edit.html',
        {'form': form, 'category': category},
    )


@role_required(User.Role.ADMIN)
def admin_category_toggle(request, pk):
    """Activate or deactivate a product category."""
    if request.method != 'POST':
        return redirect('dashboard:admin_categories')
    category = get_object_or_404(ProductCategory, pk=pk)
    category.is_active = not category.is_active
    category.save(update_fields=['is_active', 'updated_at'])
    messages.info(request, f'Category "{category.name}" {"activated" if category.is_active else "deactivated"}.')
    return redirect('dashboard:admin_categories')


@role_required(User.Role.ADMIN)
def admin_rfqs(request):
    """View all RFQs across the platform."""
    rfqs = RFQ.objects.select_related('bidder', 'supplier').prefetch_related('items__product')
    status = request.GET.get('status', '').strip()
    if status:
        rfqs = rfqs.filter(status=status)

    paginator = Paginator(rfqs.order_by('-submitted_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin_rfqs.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': RFQ.Status.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_quotations(request):
    """View all quotations across the platform."""
    quotations = Quotation.objects.select_related('rfq', 'supplier', 'bidder')
    status = request.GET.get('status', '').strip()
    if status:
        quotations = quotations.filter(status=status)

    paginator = Paginator(quotations.order_by('-issued_at'), 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin_quotations.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': Quotation.Status.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_reports(request):
    """Platform analytics and CSV report export."""
    category_breakdown = (
        ProductCategory.objects.filter(is_active=True)
        .annotate(
            total_products=Count('products'),
            approved_products=Count('products', filter=Q(products__approval_status=Product.ApprovalStatus.APPROVED)),
        )
        .order_by('-total_products')
    )
    top_suppliers = (
        SupplierProfile.objects.annotate(
            total_products=Count('products', distinct=True),
            total_quotes=Count('quotations_issued', distinct=True),
        )
        .order_by('-total_quotes', '-total_products')[:10]
    )

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="platform_category_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Category', 'Total Products', 'Approved Products'])
        for cat in category_breakdown:
            writer.writerow([cat.name, cat.total_products, cat.approved_products])
        return response

    return render(
        request,
        'dashboard/admin_reports.html',
        {
            'category_breakdown': category_breakdown,
            'top_suppliers': top_suppliers,
            'rfq_stats': {
                'total': RFQ.objects.count(),
                'quoted': RFQ.objects.filter(status=RFQ.Status.QUOTED).count(),
                'accepted': RFQ.objects.filter(status=RFQ.Status.ACCEPTED).count(),
                'declined': RFQ.objects.filter(status=RFQ.Status.DECLINED).count(),
            },
        },
    )


@role_required(User.Role.ADMIN)
def admin_settings(request):
    """Platform settings overview for administrators."""
    from django.conf import settings

    return render(
        request,
        'dashboard/admin_settings.html',
        {
            'db_engine': settings.DATABASES['default']['ENGINE'],
            'debug_mode': settings.DEBUG,
            'email_backend': settings.EMAIL_BACKEND,
        },
    )
