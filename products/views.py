"""Views for product discovery, comparison, categories, and supplier product management."""

import csv
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from accounts.models import User
from accounts.permissions import role_required
from suppliers.models import SupplierProfile
from .context_processors import COMPARE_SESSION_KEY
from .forms import ProductForm
from .models import Product, ProductCategory, ProductImage

MAX_COMPARE_ITEMS = 6


def _get_public_products_queryset():
    return Product.objects.public().select_related('supplier', 'category', 'category__parent')


def category_list(request):
    """Public directory of active product categories."""
    categories = (
        ProductCategory.objects.filter(is_active=True, parent__isnull=True)
        .prefetch_related('children')
        .annotate(
            direct_count=Count(
                'products',
                filter=Q(
                    products__is_active=True,
                    products__approval_status=Product.ApprovalStatus.APPROVED,
                    products__supplier__user__is_active=True,
                    products__supplier__verification_status__in=[
                        SupplierProfile.VerificationStatus.VERIFIED,
                        SupplierProfile.VerificationStatus.PENDING,
                    ],
                ),
            )
        )
        .order_by('name')
    )
    return render(request, 'products/category_list.html', {'categories': categories})


def product_list(request):
    """Public product search, filtering, sorting, and pagination."""
    products = _get_public_products_queryset()

    q = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    supplier_slug = request.GET.get('supplier', '').strip()
    availability = request.GET.get('availability', '').strip()
    location = request.GET.get('location', '').strip()
    min_price_raw = request.GET.get('min_price', '').strip()
    max_price_raw = request.GET.get('max_price', '').strip()
    sort = request.GET.get('sort', 'newest').strip()

    if q:
        products = products.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(category__name__icontains=q)
            | Q(brand__icontains=q)
            | Q(manufacturer__icontains=q)
            | Q(model_number__icontains=q)
            | Q(supplier__business_name__icontains=q)
            | Q(supplier__location__icontains=q)
        )

    selected_category = None
    if category_slug:
        selected_category = ProductCategory.objects.filter(slug=category_slug, is_active=True).first()
        if selected_category:
            products = products.filter(category_id__in=selected_category.get_descendant_ids())

    selected_supplier = None
    if supplier_slug:
        if supplier_slug.isdigit():
            selected_supplier = SupplierProfile.objects.filter(pk=int(supplier_slug)).first()
            products = products.filter(supplier_id=int(supplier_slug))
        else:
            selected_supplier = SupplierProfile.objects.filter(slug=supplier_slug).first()
            products = products.filter(supplier__slug=supplier_slug)

    if availability:
        products = products.filter(availability_status=availability)

    if location:
        products = products.filter(supplier__location__icontains=location)

    if min_price_raw:
        try:
            products = products.filter(price__gte=Decimal(min_price_raw))
        except InvalidOperation:
            messages.warning(request, 'Invalid minimum price filter ignored.')

    if max_price_raw:
        try:
            products = products.filter(price__lte=Decimal(max_price_raw))
        except InvalidOperation:
            messages.warning(request, 'Invalid maximum price filter ignored.')

    sort_map = {
        'price_asc': 'price',
        'price_desc': '-price',
        'newest': '-created_at',
        'name': 'name',
    }
    products = products.order_by(sort_map.get(sort, '-created_at'))

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = ProductCategory.objects.filter(is_active=True).order_by('name')
    suppliers = SupplierProfile.objects.filter(
        user__is_active=True,
        verification_status__in=[
            SupplierProfile.VerificationStatus.VERIFIED,
            SupplierProfile.VerificationStatus.PENDING,
        ],
    ).order_by('business_name')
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

    return render(
        request,
        'products/product_list.html',
        {
            'page_obj': page_obj,
            'total_results': paginator.count,
            'categories': categories,
            'suppliers': suppliers,
            'locations': locations,
            'availability_choices': Product.AvailabilityStatus.choices,
            'selected_category': selected_category,
            'selected_supplier': selected_supplier,
            'filters': {
                'q': q,
                'category': category_slug,
                'supplier': supplier_slug,
                'availability': availability,
                'location': location,
                'min_price': min_price_raw,
                'max_price': max_price_raw,
                'sort': sort,
            },
        },
    )


def product_detail(request, slug):
    """Detailed product view with technical specifications and comparable offerings."""
    product = get_object_or_404(
        Product.objects.select_related('supplier', 'category'),
        slug=slug,
    )
    is_owner = (
        request.user.is_authenticated
        and hasattr(request.user, 'supplier_profile')
        and product.supplier_id == request.user.supplier_profile.id
    )
    is_admin = request.user.is_authenticated and request.user.is_platform_admin

    if not product.is_publicly_visible and not (is_owner or is_admin):
        return render(request, 'products/product_unavailable.html', {'product': product}, status=404)

    comparable_products = (
        _get_public_products_queryset()
        .filter(category=product.category)
        .exclude(pk=product.pk)
        .order_by('price')[:4]
    )

    return render(
        request,
        'products/product_detail.html',
        {
            'product': product,
            'gallery_images': product.images.all(),
            'parsed_specs': product.parsed_specifications(),
            'comparable_products': comparable_products,
            'is_owner': is_owner,
        },
    )


def _resolve_compare_products(request):
    """Resolve products for comparison from query parameter `ids` or session."""
    raw_ids = request.GET.get('ids', '').strip()
    if raw_ids:
        product_ids = []
        for token in raw_ids.split(','):
            token = token.strip()
            if token.isdigit():
                product_ids.append(int(token))
        product_ids = product_ids[:MAX_COMPARE_ITEMS]
    else:
        product_ids = request.session.get(COMPARE_SESSION_KEY, [])

    if not product_ids:
        return []

    products_by_id = {
        p.id: p
        for p in _get_public_products_queryset().filter(id__in=product_ids)
    }
    return [products_by_id[pid] for pid in product_ids if pid in products_by_id]


def compare_products(request):
    """Side-by-side price and technical specification comparison."""
    products = _resolve_compare_products(request)

    currencies = {p.currency for p in products}
    categories = {p.category_id for p in products}
    single_currency = len(currencies) == 1
    lowest_price = min((p.price for p in products), default=None) if single_currency and products else None

    # Check if specifications or model numbers differ so users inspect before deciding
    specs_set = {(p.specifications or '').strip().lower() for p in products}
    has_spec_differences = len(categories) > 1 or len(specs_set) > 1

    comparison_items = []
    for product in products:
        comparison_items.append(
            {
                'product': product,
                'is_lowest_price': bool(lowest_price is not None and product.price == lowest_price),
                'parsed_specs': product.parsed_specifications(),
            }
        )

    return render(
        request,
        'products/compare.html',
        {
            'comparison_items': comparison_items,
            'single_currency': single_currency,
            'lowest_price': lowest_price,
            'has_spec_differences': has_spec_differences,
            'multiple_categories': len(categories) > 1,
        },
    )


def compare_export_csv(request):
    """Export the active product comparison table as a downloadable CSV file."""
    products = _resolve_compare_products(request)
    if not products:
        messages.info(request, 'Add at least one product to compare before exporting.')
        return redirect('products:compare')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="product_price_comparison.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            'Product Name',
            'Category',
            'Supplier',
            'Supplier Location',
            'Brand',
            'Manufacturer',
            'Model Number',
            'Unit',
            'Price',
            'Currency',
            'Stock Quantity',
            'Availability',
            'Technical Specifications',
            'Last Price Update',
        ]
    )
    for product in products:
        writer.writerow(
            [
                product.name,
                product.category.name,
                product.supplier.business_name,
                product.supplier.location,
                product.brand,
                product.manufacturer,
                product.model_number,
                product.unit_of_measurement,
                f'{product.price:.2f}',
                product.currency,
                product.stock_quantity,
                product.get_availability_status_display(),
                product.specifications.replace('\n', ' | '),
                product.price_updated_at.strftime('%Y-%m-%d'),
            ]
        )
    return response


def compare_add(request, product_id):
    """Add a product to the session comparison list."""
    product = get_object_or_404(_get_public_products_queryset(), pk=product_id)
    compare_ids = list(request.session.get(COMPARE_SESSION_KEY, []))

    added = False
    if product.id not in compare_ids:
        if len(compare_ids) >= MAX_COMPARE_ITEMS:
            message = f'You can compare up to {MAX_COMPARE_ITEMS} products at a time.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'message': message, 'count': len(compare_ids)}, status=400)
            messages.warning(request, message)
            return redirect(request.META.get('HTTP_REFERER') or reverse('products:compare'))
        compare_ids.append(product.id)
        request.session[COMPARE_SESSION_KEY] = compare_ids
        added = True

    message = f'Added "{product.name}" to comparison.' if added else f'"{product.name}" is already in comparison.'
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'added': added, 'message': message, 'count': len(compare_ids)})

    messages.success(request, message)
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or reverse('products:compare')
    return redirect(next_url)


def compare_remove(request, product_id):
    """Remove a product from the session comparison list."""
    compare_ids = [pid for pid in request.session.get(COMPARE_SESSION_KEY, []) if pid != product_id]
    request.session[COMPARE_SESSION_KEY] = compare_ids

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'count': len(compare_ids)})

    messages.info(request, 'Product removed from comparison.')
    return redirect(request.META.get('HTTP_REFERER') or reverse('products:compare'))


def compare_clear(request):
    """Clear all products from the session comparison list."""
    request.session[COMPARE_SESSION_KEY] = []
    messages.info(request, 'Comparison list cleared.')
    return redirect('products:compare')


# --- Supplier Product Management ---


@role_required(User.Role.SUPPLIER)
def supplier_product_list(request):
    """List products owned by the authenticated supplier."""
    supplier = request.user.supplier_profile
    products = Product.objects.select_related('category').filter(supplier=supplier)

    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if q:
        products = products.filter(Q(name__icontains=q) | Q(model_number__icontains=q) | Q(brand__icontains=q))
    if status:
        products = products.filter(approval_status=status)

    paginator = Paginator(products.order_by('-updated_at'), 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'products/supplier_product_list.html',
        {
            'page_obj': page_obj,
            'query': q,
            'selected_status': status,
            'approval_choices': Product.ApprovalStatus.choices,
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_product_create(request):
    """Allow a supplier to add a new product or service."""
    supplier = request.user.supplier_profile
    if not supplier.is_operational:
        messages.error(request, 'Your supplier account is currently suspended or deactivated.')
        return redirect('dashboard:supplier')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                product = form.save(commit=False)
                product.supplier = supplier
                product.approval_status = Product.ApprovalStatus.PENDING
                product.save()
                for img in form.cleaned_data.get('additional_images') or []:
                    ProductImage.objects.create(product=product, image=img)
            messages.success(
                request,
                f'Product "{product.name}" submitted! It will appear in public search once approved by an administrator.',
            )
            return redirect('products:supplier_list')
    else:
        form = ProductForm()

    return render(
        request,
        'products/supplier_product_form.html',
        {'form': form, 'is_edit': False},
    )


@role_required(User.Role.SUPPLIER)
def supplier_product_edit(request, pk):
    """Allow a supplier to edit one of their own products."""
    supplier = request.user.supplier_profile
    product = get_object_or_404(Product, pk=pk, supplier=supplier)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save(commit=False)
                if updated.approval_status == Product.ApprovalStatus.REJECTED:
                    updated.approval_status = Product.ApprovalStatus.PENDING
                updated.save()
                for img in form.cleaned_data.get('additional_images') or []:
                    ProductImage.objects.create(product=updated, image=img)
                delete_ids = request.POST.getlist('delete_gallery_images')
                if delete_ids:
                    ProductImage.objects.filter(product=updated, id__in=delete_ids).delete()
            messages.success(request, f'Product "{updated.name}" updated successfully.')
            return redirect('products:supplier_list')
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        'products/supplier_product_form.html',
        {
            'form': form,
            'product': product,
            'gallery_images': product.images.all(),
            'is_edit': True,
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_product_toggle_active(request, pk):
    """Toggle active visibility of a supplier's own product."""
    if request.method != 'POST':
        return redirect('products:supplier_list')
    product = get_object_or_404(Product, pk=pk, supplier=request.user.supplier_profile)
    product.is_active = not product.is_active
    product.save(update_fields=['is_active', 'updated_at'])
    state = 'activated' if product.is_active else 'deactivated'
    messages.success(request, f'Product "{product.name}" has been {state}.')
    return redirect('products:supplier_list')


@role_required(User.Role.SUPPLIER)
def supplier_product_delete(request, pk):
    """Delete a supplier's own product, or deactivate if referenced by RFQs/quotations."""
    if request.method != 'POST':
        return redirect('products:supplier_list')
    product = get_object_or_404(Product, pk=pk, supplier=request.user.supplier_profile)
    name = product.name
    try:
        product.delete()
        messages.success(request, f'Product "{name}" has been deleted.')
    except ProtectedError:
        product.is_active = False
        product.save(update_fields=['is_active', 'updated_at'])
        messages.warning(
            request,
            f'Product "{name}" is linked to existing RFQs or quotations, so it was deactivated instead of deleted.',
        )
    return redirect('products:supplier_list')
