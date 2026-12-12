"""Views for RFQ submission, supplier quotation responses, comparison, and PDF downloads."""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from accounts.models import User
from accounts.permissions import role_required
from notifications.models import Notification
from notifications.services import create_notification
from products.models import Product
from .context_processors import QUOTE_BASKET_SESSION_KEY, QUOTE_DRAFT_SESSION_KEY
from .forms import QuotationForm, QuotationItemFormSet, RFQCreateForm
from .models import Quotation, QuotationItem, RFQ, RFQItem
from .pdf import generate_quotation_pdf, generate_rfq_pdf


def _assert_rfq_access(user, rfq: RFQ):
    is_bidder = rfq.bidder_id == user.id
    is_supplier = hasattr(user, 'supplier_profile') and rfq.supplier_id == user.supplier_profile.id
    if not (is_bidder or is_supplier or user.is_platform_admin):
        raise PermissionDenied('You do not have permission to access this RFQ.')


def _assert_quotation_access(user, quotation: Quotation):
    is_bidder = quotation.bidder_id == user.id
    is_supplier = hasattr(user, 'supplier_profile') and quotation.supplier_id == user.supplier_profile.id
    if not (is_bidder or is_supplier or user.is_platform_admin):
        raise PermissionDenied('You do not have permission to access this quotation.')


@role_required(User.Role.BIDDER)
def rfq_create(request):
    """Create and submit an RFQ to one or multiple suppliers."""
    public_products = Product.objects.public().select_related('supplier', 'category').order_by('name')

    initial_ids = []
    single_product_id = request.GET.get('product', '').strip()
    multi_product_ids = request.GET.get('products', '').strip()

    if single_product_id.isdigit():
        initial_ids.append(int(single_product_id))
    elif multi_product_ids:
        initial_ids.extend(int(x) for x in multi_product_ids.split(',') if x.strip().isdigit())

    # Prioritize pre-selected products and same-category alternatives at the top
    selected_products_qs = public_products.filter(id__in=initial_ids) if initial_ids else Product.objects.none()
    if selected_products_qs.exists():
        category_ids = list(selected_products_qs.values_list('category_id', flat=True).distinct())
        candidate_products = public_products.filter(category_id__in=category_ids)
    else:
        candidate_products = public_products[:50]

    bidder_profile = getattr(request.user, 'bidder_profile', None)
    initial_data = {
        'products': initial_ids,
        'delivery_location': bidder_profile.address if bidder_profile and bidder_profile.address else '',
    }
    if selected_products_qs.count() == 1:
        initial_data['unit_of_measurement'] = selected_products_qs.first().unit_of_measurement

    if request.method == 'POST':
        form = RFQCreateForm(request.POST, product_queryset=public_products)
        if form.is_valid():
            selected_products = list(form.cleaned_data['products'].select_related('supplier', 'supplier__user'))
            quantity = form.cleaned_data['quantity']
            custom_unit = form.cleaned_data.get('unit_of_measurement', '').strip()
            specs = form.cleaned_data.get('additional_specifications', '').strip()
            delivery_location = form.cleaned_data['delivery_location']
            required_date = form.cleaned_data['required_delivery_date']
            instructions = form.cleaned_data.get('additional_instructions', '').strip()

            # Group selected products by supplier so each supplier receives one dedicated RFQ
            products_by_supplier = defaultdict(list)
            for prod in selected_products:
                products_by_supplier[prod.supplier].append(prod)

            batch_ref = f'BATCH-{uuid.uuid4().hex[:8].upper()}'
            created_rfqs = []

            with transaction.atomic():
                for supplier, items in products_by_supplier.items():
                    rfq = RFQ.objects.create(
                        batch_reference=batch_ref,
                        bidder=request.user,
                        supplier=supplier,
                        delivery_location=delivery_location,
                        required_delivery_date=required_date,
                        additional_instructions=instructions,
                        status=RFQ.Status.PENDING,
                    )
                    for prod in items:
                        RFQItem.objects.create(
                            rfq=rfq,
                            product=prod,
                            quantity=quantity,
                            unit_of_measurement=custom_unit or prod.unit_of_measurement,
                            additional_specifications=specs,
                        )
                    created_rfqs.append(rfq)

                    create_notification(
                        recipient=supplier.user,
                        title=f'New RFQ Received: {rfq.reference_number}',
                        message=(
                            f'{request.user.full_name} requested a quotation for '
                            f'{", ".join(p.name for p in items)} (Qty: {quantity}).'
                        ),
                        notification_type=Notification.Type.RFQ_RECEIVED,
                        link_url=reverse('quotations:rfq_detail', kwargs={'reference': rfq.reference_number}),
                        send_email=True,
                    )

                create_notification(
                    recipient=request.user,
                    title=f'RFQ Submitted ({len(created_rfqs)} supplier{"s" if len(created_rfqs) > 1 else ""})',
                    message=(
                        f'Your quotation request batch {batch_ref} was sent to '
                        f'{", ".join(r.supplier.business_name for r in created_rfqs)}.'
                    ),
                    notification_type=Notification.Type.RFQ_SUBMITTED,
                    link_url=reverse('quotations:bidder_rfq_list'),
                )

            messages.success(
                request,
                f'RFQ submitted successfully to {len(created_rfqs)} supplier(s)! '
                f'Reference(s): {", ".join(r.reference_number for r in created_rfqs)}.',
            )
            if len(created_rfqs) == 1:
                return redirect('quotations:rfq_detail', reference=created_rfqs[0].reference_number)
            return redirect('quotations:bidder_rfq_list')
    else:
        form = RFQCreateForm(initial=initial_data, product_queryset=candidate_products)

    return render(
        request,
        'quotations/rfq_form.html',
        {
            'form': form,
            'candidate_products': candidate_products,
            'preselected_ids': set(initial_ids),
        },
    )


@role_required(User.Role.BIDDER)
def bidder_rfq_list(request):
    """List RFQs submitted by the authenticated bidder."""
    rfqs = (
        RFQ.objects.select_related('supplier')
        .prefetch_related('items__product', 'quotations')
        .filter(bidder=request.user)
    )
    status = request.GET.get('status', '').strip()
    if status:
        rfqs = rfqs.filter(status=status)

    paginator = Paginator(rfqs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'quotations/bidder_rfq_list.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': RFQ.Status.choices,
        },
    )


@role_required(User.Role.BIDDER)
def bidder_quotation_list(request):
    """List quotations received by the authenticated bidder."""
    quotations = (
        Quotation.objects.select_related('rfq', 'supplier')
        .prefetch_related('items')
        .filter(bidder=request.user)
    )
    status = request.GET.get('status', '').strip()
    if status:
        quotations = quotations.filter(status=status)

    paginator = Paginator(quotations, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'quotations/bidder_quotation_list.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': Quotation.Status.choices,
        },
    )


@role_required(User.Role.BIDDER)
def bidder_quotation_compare(request):
    """Compare quotations received by the bidder side by side."""
    quotations = (
        Quotation.objects.select_related('rfq', 'supplier')
        .prefetch_related('items__product')
        .filter(bidder=request.user)
    )
    batch = request.GET.get('batch', '').strip()
    raw_ids = request.GET.get('ids', '').strip()

    if batch:
        quotations = quotations.filter(rfq__batch_reference=batch)
    elif raw_ids:
        id_list = [int(x) for x in raw_ids.split(',') if x.strip().isdigit()]
        quotations = quotations.filter(id__in=id_list)
    else:
        quotations = quotations.exclude(status__in=[Quotation.Status.DECLINED, Quotation.Status.CANCELLED])[:6]

    quotations = list(quotations)
    currencies = {q.currency for q in quotations}
    single_currency = len(currencies) == 1
    lowest_total = min((q.total_amount for q in quotations), default=None) if single_currency and quotations else None

    rows = [
        {
            'quotation': q,
            'is_lowest_total': bool(lowest_total is not None and q.total_amount == lowest_total),
        }
        for q in quotations
    ]
    return render(
        request,
        'quotations/quotation_compare.html',
        {
            'comparison_rows': rows,
            'single_currency': single_currency,
            'lowest_total': lowest_total,
            'batch': batch,
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_rfq_list(request):
    """List incoming RFQs for the authenticated supplier."""
    supplier = request.user.supplier_profile
    rfqs = (
        RFQ.objects.select_related('bidder', 'bidder__bidder_profile')
        .prefetch_related('items__product', 'quotations')
        .filter(supplier=supplier)
    )
    status = request.GET.get('status', '').strip()
    if status:
        rfqs = rfqs.filter(status=status)

    paginator = Paginator(rfqs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'quotations/supplier_rfq_list.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': RFQ.Status.choices,
        },
    )


@role_required(User.Role.SUPPLIER)
def supplier_quotation_list(request):
    """Quotation history submitted by the authenticated supplier."""
    supplier = request.user.supplier_profile
    quotations = (
        Quotation.objects.select_related('rfq', 'bidder')
        .prefetch_related('items')
        .filter(supplier=supplier)
    )
    status = request.GET.get('status', '').strip()
    if status:
        quotations = quotations.filter(status=status)

    paginator = Paginator(quotations, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'quotations/supplier_quotation_list.html',
        {
            'page_obj': page_obj,
            'selected_status': status,
            'status_choices': Quotation.Status.choices,
        },
    )


@login_required
def rfq_detail(request, reference):
    """View details of a specific RFQ (accessible only to owning bidder, supplier, or admin)."""
    rfq = get_object_or_404(
        RFQ.objects.select_related('bidder', 'bidder__bidder_profile', 'supplier')
        .prefetch_related('items__product', 'quotations'),
        reference_number=reference,
    )
    _assert_rfq_access(request.user, rfq)

    # Mark as VIEWED when the supplier opens a PENDING RFQ
    is_supplier_owner = hasattr(request.user, 'supplier_profile') and rfq.supplier_id == request.user.supplier_profile.id
    if is_supplier_owner and rfq.status == RFQ.Status.PENDING:
        rfq.status = RFQ.Status.VIEWED
        rfq.save(update_fields=['status', 'updated_at'])

    return render(
        request,
        'quotations/rfq_detail.html',
        {
            'rfq': rfq,
            'is_supplier_owner': is_supplier_owner,
            'is_bidder_owner': rfq.bidder_id == request.user.id,
        },
    )


@role_required(User.Role.BIDDER)
def rfq_cancel(request, reference):
    """Allow a bidder to cancel a pending or viewed RFQ."""
    if request.method != 'POST':
        return redirect('quotations:rfq_detail', reference=reference)
    rfq = get_object_or_404(RFQ, reference_number=reference, bidder=request.user)
    if rfq.status not in {RFQ.Status.PENDING, RFQ.Status.VIEWED}:
        messages.warning(request, 'Only pending or viewed RFQs can be cancelled.')
        return redirect('quotations:rfq_detail', reference=reference)

    rfq.status = RFQ.Status.CANCELLED
    rfq.save(update_fields=['status', 'updated_at'])
    messages.info(request, f'RFQ {rfq.reference_number} has been cancelled.')
    return redirect('quotations:bidder_rfq_list')


@role_required(User.Role.SUPPLIER)
def rfq_decline(request, reference):
    """Allow a supplier to decline an incoming RFQ."""
    if request.method != 'POST':
        return redirect('quotations:rfq_detail', reference=reference)
    rfq = get_object_or_404(RFQ, reference_number=reference, supplier=request.user.supplier_profile)
    if rfq.status not in {RFQ.Status.PENDING, RFQ.Status.VIEWED}:
        messages.warning(request, 'This RFQ can no longer be declined.')
        return redirect('quotations:rfq_detail', reference=reference)

    rfq.status = RFQ.Status.DECLINED
    rfq.save(update_fields=['status', 'updated_at'])
    create_notification(
        recipient=rfq.bidder,
        title=f'RFQ Declined: {rfq.reference_number}',
        message=f'{rfq.supplier.business_name} declined your quotation request {rfq.reference_number}.',
        notification_type=Notification.Type.QUOTATION_DECLINED,
        link_url=reverse('quotations:rfq_detail', kwargs={'reference': rfq.reference_number}),
    )
    messages.info(request, f'RFQ {rfq.reference_number} declined.')
    return redirect('quotations:supplier_rfq_list')


@role_required(User.Role.SUPPLIER)
def quotation_create(request, reference):
    """Prepare and submit an official quotation for an incoming RFQ."""
    supplier = request.user.supplier_profile
    rfq = get_object_or_404(
        RFQ.objects.select_related('bidder', 'supplier').prefetch_related('items__product'),
        reference_number=reference,
        supplier=supplier,
    )

    if rfq.status in {RFQ.Status.CANCELLED, RFQ.Status.DECLINED, RFQ.Status.ACCEPTED}:
        messages.error(request, f'Cannot submit a quotation because RFQ {rfq.reference_number} is {rfq.get_status_display()}.')
        return redirect('quotations:rfq_detail', reference=rfq.reference_number)

    rfq_items = list(rfq.items.all())
    default_currency = rfq_items[0].product.currency if rfq_items else 'RWF'

    if request.method == 'POST':
        quotation = Quotation(
            rfq=rfq,
            supplier=supplier,
            bidder=rfq.bidder,
            status=Quotation.Status.QUOTED,
        )
        form = QuotationForm(request.POST, request.FILES, instance=quotation)
        formset = QuotationItemFormSet(request.POST, instance=quotation)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                quotation = form.save(commit=False)
                quotation.rfq = rfq
                quotation.supplier = supplier
                quotation.bidder = rfq.bidder
                quotation.status = Quotation.Status.QUOTED
                quotation.save()

                items = formset.save(commit=False)
                for idx, item in enumerate(items):
                    item.quotation = quotation
                    if idx < len(rfq_items):
                        item.rfq_item = rfq_items[idx]
                    item.save()

                quotation.recalculate_totals(save=True)
                rfq.status = RFQ.Status.QUOTED
                rfq.save(update_fields=['status', 'updated_at'])

                quote_url = reverse('quotations:quotation_detail', kwargs={'reference': quotation.reference_number})
                create_notification(
                    recipient=rfq.bidder,
                    title=f'Quotation Received: {quotation.reference_number}',
                    message=(
                        f'{supplier.business_name} submitted quotation {quotation.reference_number} '
                        f'for {quotation.currency} {quotation.total_amount:,.2f} (RFQ {rfq.reference_number}).'
                    ),
                    notification_type=Notification.Type.QUOTATION_RECEIVED,
                    link_url=quote_url,
                    send_email=True,
                )
                create_notification(
                    recipient=supplier.user,
                    title=f'Quotation Submitted: {quotation.reference_number}',
                    message=f'You submitted quotation {quotation.reference_number} for RFQ {rfq.reference_number}.',
                    notification_type=Notification.Type.QUOTATION_SUBMITTED,
                    link_url=quote_url,
                )

            messages.success(request, f'Quotation {quotation.reference_number} submitted successfully!')
            return redirect('quotations:quotation_detail', reference=quotation.reference_number)
    else:
        quotation = Quotation(rfq=rfq, supplier=supplier, bidder=rfq.bidder, currency=default_currency)
        form = QuotationForm(instance=quotation)
        initial_items = [
            {
                'product': item.product_id,
                'product_name': item.product.name,
                'unit_of_measurement': item.unit_of_measurement,
                'quantity': item.quantity,
                'unit_price': item.product.price,
            }
            for item in rfq_items
        ]
        # Dynamically match extra forms to RFQ item count
        DynamicFormSet = QuotationItemFormSet
        DynamicFormSet.extra = len(initial_items)
        formset = DynamicFormSet(instance=quotation, initial=initial_items)
        DynamicFormSet.extra = 0

    return render(
        request,
        'quotations/quotation_form.html',
        {
            'rfq': rfq,
            'form': form,
            'formset': formset,
        },
    )


@login_required
def quotation_detail(request, reference):
    """Display full quotation details (accessible only to owning bidder, supplier, or admin)."""
    quotation = get_object_or_404(
        Quotation.objects.select_related('rfq', 'supplier', 'bidder', 'bidder__bidder_profile')
        .prefetch_related('items__product'),
        reference_number=reference,
    )
    _assert_quotation_access(request.user, quotation)
    return render(
        request,
        'quotations/quotation_detail.html',
        {
            'quotation': quotation,
            'is_bidder_owner': quotation.bidder_id == request.user.id,
            'is_supplier_owner': (
                hasattr(request.user, 'supplier_profile')
                and quotation.supplier_id == request.user.supplier_profile.id
            ),
        },
    )


@role_required(User.Role.BIDDER)
def quotation_accept(request, reference):
    """Allow a bidder to accept a received quotation."""
    if request.method != 'POST':
        return redirect('quotations:quotation_detail', reference=reference)
    quotation = get_object_or_404(
        Quotation.objects.select_related('rfq', 'supplier__user'),
        reference_number=reference,
        bidder=request.user,
    )
    if quotation.status != Quotation.Status.QUOTED:
        messages.warning(request, 'Only active quoted offers can be accepted.')
        return redirect('quotations:quotation_detail', reference=reference)

    with transaction.atomic():
        quotation.status = Quotation.Status.ACCEPTED
        quotation.save(update_fields=['status', 'updated_at'])
        quotation.rfq.status = RFQ.Status.ACCEPTED
        quotation.rfq.save(update_fields=['status', 'updated_at'])

        create_notification(
            recipient=quotation.supplier.user,
            title=f'Quotation Accepted: {quotation.reference_number}',
            message=(
                f'{request.user.full_name} accepted your quotation {quotation.reference_number} '
                f'({quotation.currency} {quotation.total_amount:,.2f}).'
            ),
            notification_type=Notification.Type.QUOTATION_ACCEPTED,
            link_url=reverse('quotations:quotation_detail', kwargs={'reference': quotation.reference_number}),
            send_email=True,
        )

    messages.success(request, f'Quotation {quotation.reference_number} accepted!')
    return redirect('quotations:quotation_detail', reference=quotation.reference_number)


@role_required(User.Role.BIDDER)
def quotation_decline(request, reference):
    """Allow a bidder to decline a received quotation."""
    if request.method != 'POST':
        return redirect('quotations:quotation_detail', reference=reference)
    quotation = get_object_or_404(
        Quotation.objects.select_related('rfq', 'supplier__user'),
        reference_number=reference,
        bidder=request.user,
    )
    if quotation.status != Quotation.Status.QUOTED:
        messages.warning(request, 'Only active quoted offers can be declined.')
        return redirect('quotations:quotation_detail', reference=reference)

    with transaction.atomic():
        quotation.status = Quotation.Status.DECLINED
        quotation.save(update_fields=['status', 'updated_at'])
        create_notification(
            recipient=quotation.supplier.user,
            title=f'Quotation Declined: {quotation.reference_number}',
            message=f'{request.user.full_name} declined quotation {quotation.reference_number}.',
            notification_type=Notification.Type.QUOTATION_DECLINED,
            link_url=reverse('quotations:quotation_detail', kwargs={'reference': quotation.reference_number}),
        )

    messages.info(request, f'Quotation {quotation.reference_number} declined.')
    return redirect('quotations:quotation_detail', reference=quotation.reference_number)


@login_required
def quotation_print(request, reference):
    """Clean printable HTML quotation view."""
    quotation = get_object_or_404(
        Quotation.objects.select_related('rfq', 'supplier', 'bidder', 'bidder__bidder_profile')
        .prefetch_related('items__product'),
        reference_number=reference,
    )
    _assert_quotation_access(request.user, quotation)
    return render(request, 'quotations/quotation_print.html', {'quotation': quotation})


@login_required
def quotation_pdf(request, reference):
    """Generate and download a PDF quotation document."""
    quotation = get_object_or_404(
        Quotation.objects.select_related('rfq', 'supplier', 'bidder', 'bidder__bidder_profile')
        .prefetch_related('items__product'),
        reference_number=reference,
    )
    _assert_quotation_access(request.user, quotation)
    pdf_bytes = generate_quotation_pdf(quotation)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Quotation_{quotation.reference_number}.pdf"'
    return response


@login_required
def rfq_pdf(request, reference):
    """Generate and download an official PDF for a submitted RFQ."""
    rfq = get_object_or_404(
        RFQ.objects.select_related('bidder', 'bidder__bidder_profile', 'supplier').prefetch_related('items__product'),
        reference_number=reference,
    )
    _assert_rfq_access(request.user, rfq)
    groups = [
        {
            'supplier': rfq.supplier,
            'items': [
                {
                    'product': item.product,
                    'quantity': item.quantity,
                    'unit_of_measurement': item.unit_of_measurement,
                    'additional_specifications': item.additional_specifications,
                }
                for item in rfq.items.all()
            ],
        }
    ]
    pdf_bytes = generate_rfq_pdf(
        bidder=rfq.bidder,
        supplier_groups=groups,
        delivery_location=rfq.delivery_location,
        required_delivery_date=rfq.required_delivery_date,
        additional_instructions=rfq.additional_instructions,
        reference_number=rfq.reference_number,
        is_preview=False,
    )
    disposition = 'inline' if request.GET.get('inline') == '1' else 'attachment'
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'{disposition}; filename="RFQ_{rfq.reference_number}.pdf"'
    return response


# --- Quote Basket & Pre-Send Preview Workflow ---


def _get_basket_dict(request) -> dict[str, dict]:
    raw = request.session.get(QUOTE_BASKET_SESSION_KEY, {})
    if isinstance(raw, list):
        return {str(pid): {'quantity': 1, 'unit': '', 'specs': ''} for pid in raw if str(pid).isdigit()}
    if isinstance(raw, dict):
        return dict(raw)
    return {}


def _build_basket_groups(request, basket_dict: dict[str, dict]):
    product_ids = [int(pid) for pid in basket_dict.keys() if str(pid).isdigit()]
    if not product_ids:
        return [], []
    products = list(
        Product.objects.public()
        .select_related('supplier', 'supplier__user', 'category')
        .filter(id__in=product_ids)
        .order_by('supplier__business_name', 'name')
    )
    groups_map = defaultdict(list)
    items_flat = []
    for product in products:
        entry = basket_dict.get(str(product.id), {})
        qty = max(1, int(entry.get('quantity') or 1))
        unit = (entry.get('unit') or product.unit_of_measurement).strip()
        specs = (entry.get('specs') or '').strip()
        row = {
            'product': product,
            'quantity': qty,
            'unit_of_measurement': unit,
            'additional_specifications': specs,
            'estimated_subtotal': product.price * qty,
        }
        groups_map[product.supplier].append(row)
        items_flat.append(row)
    supplier_groups = [{'supplier': sup, 'items': rows} for sup, rows in groups_map.items()]
    return supplier_groups, items_flat


def quote_basket_add(request, product_id):
    """Add a product to the bidder's Quote Basket."""
    if request.user.is_authenticated and not request.user.is_bidder:
        msg = 'Only bidder accounts can add products to a quote request.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'message': msg}, status=403)
        messages.warning(request, msg)
        return redirect(request.META.get('HTTP_REFERER') or reverse('products:list'))

    product = get_object_or_404(Product.objects.public(), pk=product_id)
    basket = _get_basket_dict(request)
    pid_key = str(product.id)
    added = pid_key not in basket
    if added:
        if len(basket) >= 25:
            msg = 'Your quote basket can hold up to 25 products at once.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'message': msg, 'count': len(basket)}, status=400)
            messages.warning(request, msg)
            return redirect(request.META.get('HTTP_REFERER') or reverse('quotations:quote_basket'))
        basket[pid_key] = {
            'quantity': 1,
            'unit': product.unit_of_measurement,
            'specs': '',
        }
        request.session[QUOTE_BASKET_SESSION_KEY] = basket

    msg = f'Added "{product.name}" to your quote request.' if added else f'"{product.name}" is already in your quote request.'
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'added': added, 'count': len(basket), 'message': msg})

    messages.success(request, msg)
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or reverse('quotations:quote_basket')
    return redirect(next_url)


def quote_basket_remove(request, product_id):
    """Remove a product from the Quote Basket."""
    basket = _get_basket_dict(request)
    basket.pop(str(product_id), None)
    request.session[QUOTE_BASKET_SESSION_KEY] = basket
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'count': len(basket)})
    messages.info(request, 'Product removed from quote request.')
    return redirect('quotations:quote_basket')


def quote_basket_clear(request):
    """Clear all items and draft data from the Quote Basket."""
    request.session[QUOTE_BASKET_SESSION_KEY] = {}
    request.session.pop(QUOTE_DRAFT_SESSION_KEY, None)
    messages.info(request, 'Quote basket cleared.')
    return redirect('quotations:quote_basket')


@role_required(User.Role.BIDDER)
def quote_basket_view(request):
    """Configure quantities and delivery details for items in the Quote Basket before previewing."""
    basket = _get_basket_dict(request)
    supplier_groups, items_flat = _build_basket_groups(request, basket)

    bidder_profile = getattr(request.user, 'bidder_profile', None)
    saved_draft = request.session.get(QUOTE_DRAFT_SESSION_KEY, {})
    default_location = saved_draft.get('delivery_location') or (
        bidder_profile.address if bidder_profile and bidder_profile.address else ''
    )
    default_date = saved_draft.get('required_delivery_date') or (date.today() + timedelta(days=7)).isoformat()
    default_instructions = saved_draft.get('additional_instructions', '')

    if request.method == 'POST':
        if not items_flat:
            messages.warning(request, 'Add at least one product before previewing your quote request.')
            return redirect('products:list')

        errors = []
        updated_basket = {}
        for row in items_flat:
            prod = row['product']
            pid = str(prod.id)
            raw_qty = request.POST.get(f'qty_{pid}', '1').strip()
            raw_unit = request.POST.get(f'unit_{pid}', prod.unit_of_measurement).strip()
            raw_specs = request.POST.get(f'specs_{pid}', '').strip()
            try:
                qty = int(raw_qty)
                if qty < 1:
                    raise ValueError
            except ValueError:
                errors.append(f'Invalid quantity for "{prod.name}". Must be at least 1.')
                qty = 1
            updated_basket[pid] = {
                'quantity': qty,
                'unit': raw_unit or prod.unit_of_measurement,
                'specs': raw_specs,
            }

        delivery_location = request.POST.get('delivery_location', '').strip()
        raw_date = request.POST.get('required_delivery_date', '').strip()
        additional_instructions = request.POST.get('additional_instructions', '').strip()

        if not delivery_location:
            errors.append('Delivery location is required.')
        try:
            parsed_date = date.fromisoformat(raw_date)
            if parsed_date < date.today():
                errors.append('Required delivery date cannot be in the past.')
        except ValueError:
            errors.append('Please enter a valid required delivery date.')

        request.session[QUOTE_BASKET_SESSION_KEY] = updated_basket
        request.session[QUOTE_DRAFT_SESSION_KEY] = {
            'delivery_location': delivery_location,
            'required_delivery_date': raw_date,
            'additional_instructions': additional_instructions,
        }

        if errors:
            for err in errors:
                messages.error(request, err)
            supplier_groups, items_flat = _build_basket_groups(request, updated_basket)
            default_location = delivery_location
            default_date = raw_date
            default_instructions = additional_instructions
        else:
            return redirect('quotations:quote_basket_preview')

    return render(
        request,
        'quotations/quote_basket.html',
        {
            'supplier_groups': supplier_groups,
            'items_flat': items_flat,
            'delivery_location': default_location,
            'required_delivery_date': default_date,
            'additional_instructions': default_instructions,
        },
    )


@role_required(User.Role.BIDDER)
def quote_basket_preview(request):
    """Preview the complete Quote Request (HTML + embedded/downloadable PDF) before sending to suppliers."""
    basket = _get_basket_dict(request)
    draft = request.session.get(QUOTE_DRAFT_SESSION_KEY)
    supplier_groups, items_flat = _build_basket_groups(request, basket)

    if not items_flat:
        messages.warning(request, 'Your quote basket is empty.')
        return redirect('products:list')

    if not draft or not draft.get('delivery_location') or not draft.get('required_delivery_date'):
        messages.info(request, 'Complete delivery details to preview your quote request.')
        return redirect('quotations:quote_basket')

    return render(
        request,
        'quotations/quote_preview.html',
        {
            'supplier_groups': supplier_groups,
            'items_flat': items_flat,
            'draft': draft,
        },
    )


@role_required(User.Role.BIDDER)
def quote_basket_preview_pdf(request):
    """Stream a PDF preview of the draft Quote Request before sending to suppliers."""
    basket = _get_basket_dict(request)
    draft = request.session.get(QUOTE_DRAFT_SESSION_KEY)
    supplier_groups, items_flat = _build_basket_groups(request, basket)

    if not items_flat or not draft:
        messages.warning(request, 'Prepare your quote request first before previewing the PDF.')
        return redirect('quotations:quote_basket')

    pdf_bytes = generate_rfq_pdf(
        bidder=request.user,
        supplier_groups=supplier_groups,
        delivery_location=draft.get('delivery_location', ''),
        required_delivery_date=draft.get('required_delivery_date', ''),
        additional_instructions=draft.get('additional_instructions', ''),
        reference_number='DRAFT PREVIEW',
        is_preview=True,
    )
    disposition = 'attachment' if request.GET.get('download') == '1' else 'inline'
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'{disposition}; filename="Quote_Request_Preview.pdf"'
    return response


@role_required(User.Role.BIDDER)
def quote_basket_send(request):
    """Confirm and dispatch the previewed Quote Request(s) to the selected supplier(s)."""
    if request.method != 'POST':
        return redirect('quotations:quote_basket_preview')

    basket = _get_basket_dict(request)
    draft = request.session.get(QUOTE_DRAFT_SESSION_KEY)
    supplier_groups, items_flat = _build_basket_groups(request, basket)

    if not items_flat or not draft:
        messages.warning(request, 'Your quote draft has expired or is empty.')
        return redirect('quotations:quote_basket')

    try:
        required_date = date.fromisoformat(draft['required_delivery_date'])
    except (KeyError, ValueError):
        messages.error(request, 'Invalid delivery date. Please review your quote details.')
        return redirect('quotations:quote_basket')

    batch_ref = f'BATCH-{uuid.uuid4().hex[:8].upper()}'
    created_rfqs = []

    with transaction.atomic():
        for group in supplier_groups:
            supplier = group['supplier']
            rfq = RFQ.objects.create(
                batch_reference=batch_ref,
                bidder=request.user,
                supplier=supplier,
                delivery_location=draft['delivery_location'],
                required_delivery_date=required_date,
                additional_instructions=draft.get('additional_instructions', ''),
                status=RFQ.Status.PENDING,
            )
            for row in group['items']:
                RFQItem.objects.create(
                    rfq=rfq,
                    product=row['product'],
                    quantity=row['quantity'],
                    unit_of_measurement=row['unit_of_measurement'],
                    additional_specifications=row['additional_specifications'],
                )
            created_rfqs.append(rfq)

            create_notification(
                recipient=supplier.user,
                title=f'New RFQ Received: {rfq.reference_number}',
                message=(
                    f'{request.user.full_name} requested a quotation for '
                    f'{", ".join(r["product"].name for r in group["items"])}.'
                ),
                notification_type=Notification.Type.RFQ_RECEIVED,
                link_url=reverse('quotations:rfq_detail', kwargs={'reference': rfq.reference_number}),
                send_email=True,
            )

        create_notification(
            recipient=request.user,
            title=f'RFQ Submitted ({len(created_rfqs)} supplier{"s" if len(created_rfqs) > 1 else ""})',
            message=(
                f'Your quotation request batch {batch_ref} was sent to '
                f'{", ".join(r.supplier.business_name for r in created_rfqs)}.'
            ),
            notification_type=Notification.Type.RFQ_SUBMITTED,
            link_url=reverse('quotations:bidder_rfq_list'),
        )

    request.session[QUOTE_BASKET_SESSION_KEY] = {}
    request.session.pop(QUOTE_DRAFT_SESSION_KEY, None)

    messages.success(
        request,
        f'Quote request sent to {len(created_rfqs)} supplier(s)! '
        f'Reference(s): {", ".join(r.reference_number for r in created_rfqs)}.',
    )
    if len(created_rfqs) == 1:
        return redirect('quotations:rfq_detail', reference=created_rfqs[0].reference_number)
    return redirect('quotations:bidder_rfq_list')
