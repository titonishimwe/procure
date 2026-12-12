"""Models for Request for Quotation (RFQ) and Supplier Quotations."""

import uuid
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from config.validators import validate_document_file
from products.models import Product
from suppliers.models import SupplierProfile


def _generate_ref(prefix: str) -> str:
    date_part = timezone.now().strftime('%Y%m%d')
    rand_part = uuid.uuid4().hex[:6].upper()
    return f'{prefix}-{date_part}-{rand_part}'


class RFQ(models.Model):
    """Request for Quotation sent by a bidder to a supplier."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        VIEWED = 'VIEWED', 'Viewed'
        QUOTED = 'QUOTED', 'Quoted'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        DECLINED = 'DECLINED', 'Declined'
        EXPIRED = 'EXPIRED', 'Expired'
        CANCELLED = 'CANCELLED', 'Cancelled'

    reference_number = models.CharField(max_length=32, unique=True, db_index=True, blank=True)
    batch_reference = models.CharField(
        max_length=32,
        blank=True,
        db_index=True,
        help_text='Shared batch code when one request is sent to multiple suppliers.',
    )
    bidder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='rfqs_submitted',
    )
    supplier = models.ForeignKey(
        SupplierProfile,
        on_delete=models.CASCADE,
        related_name='rfqs_received',
    )
    delivery_location = models.CharField(max_length=250)
    required_delivery_date = models.DateField()
    additional_instructions = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'RFQ'
        verbose_name_plural = 'RFQs'
        ordering = ['-submitted_at']
        indexes = [
            models.Index(fields=['bidder', 'status', '-submitted_at']),
            models.Index(fields=['supplier', 'status', '-submitted_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_number:
            ref = _generate_ref('RFQ')
            while RFQ.objects.filter(reference_number=ref).exists():
                ref = _generate_ref('RFQ')
            self.reference_number = ref
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.reference_number} -> {self.supplier.business_name}'

    def get_absolute_url(self):
        return reverse('quotations:rfq_detail', kwargs={'reference': self.reference_number})


class RFQItem(models.Model):
    """Line item inside an RFQ."""

    rfq = models.ForeignKey(
        RFQ,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='rfq_items',
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_of_measurement = models.CharField(max_length=50)
    additional_specifications = models.TextField(blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.product.name} x {self.quantity} {self.unit_of_measurement}'


class Quotation(models.Model):
    """Official price quotation submitted by a supplier in response to an RFQ."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        VIEWED = 'VIEWED', 'Viewed'
        QUOTED = 'QUOTED', 'Quoted'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        DECLINED = 'DECLINED', 'Declined'
        EXPIRED = 'EXPIRED', 'Expired'
        CANCELLED = 'CANCELLED', 'Cancelled'

    reference_number = models.CharField(max_length=32, unique=True, db_index=True, blank=True)
    rfq = models.ForeignKey(
        RFQ,
        on_delete=models.CASCADE,
        related_name='quotations',
    )
    supplier = models.ForeignKey(
        SupplierProfile,
        on_delete=models.CASCADE,
        related_name='quotations_issued',
    )
    bidder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='quotations_received',
    )
    currency = models.CharField(max_length=10, default='RWF')
    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    delivery_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    validity_days = models.PositiveIntegerField(
        default=14,
        validators=[MinValueValidator(1)],
        help_text='Number of days this quotation remains valid.',
    )
    valid_until = models.DateField(null=True, blank=True)
    delivery_estimate = models.CharField(
        max_length=150,
        help_text='Estimated delivery timeline, e.g., 3-5 business days.',
    )
    terms_and_conditions = models.TextField(blank=True)
    attachment = models.FileField(
        upload_to='quotations/attachments/',
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.QUOTED,
        db_index=True,
    )
    issued_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-issued_at']
        indexes = [
            models.Index(fields=['bidder', 'status', '-issued_at']),
            models.Index(fields=['supplier', 'status', '-issued_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_number:
            ref = _generate_ref('QT')
            while Quotation.objects.filter(reference_number=ref).exists():
                ref = _generate_ref('QT')
            self.reference_number = ref

        if not self.valid_until and self.validity_days:
            base_date = self.issued_at.date() if self.issued_at else timezone.now().date()
            self.valid_until = base_date + timedelta(days=self.validity_days)

        self.total_amount = (
            Decimal(self.subtotal) + Decimal(self.delivery_cost) + Decimal(self.tax_amount)
        ).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    def recalculate_totals(self, save: bool = True) -> Decimal:
        """Compute subtotal and total_amount from QuotationItem rows using Decimal."""
        subtotal = sum(
            (item.line_total for item in self.items.all()),
            Decimal('0.00'),
        ).quantize(Decimal('0.01'))
        self.subtotal = subtotal
        self.total_amount = (
            subtotal + Decimal(self.delivery_cost) + Decimal(self.tax_amount)
        ).quantize(Decimal('0.01'))
        if save:
            self.save(update_fields=['subtotal', 'total_amount', 'updated_at'])
        return self.total_amount

    @property
    def is_expired(self) -> bool:
        if self.status == self.Status.EXPIRED:
            return True
        if self.valid_until and self.status == self.Status.QUOTED:
            return self.valid_until < timezone.now().date()
        return False

    def __str__(self):
        return f'{self.reference_number} ({self.supplier.business_name})'

    def get_absolute_url(self):
        return reverse('quotations:quotation_detail', kwargs={'reference': self.reference_number})


class QuotationItem(models.Model):
    """Line item pricing inside a Quotation."""

    quotation = models.ForeignKey(
        Quotation,
        on_delete=models.CASCADE,
        related_name='items',
    )
    rfq_item = models.ForeignKey(
        RFQItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='quotation_items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='quotation_items',
    )
    product_name = models.CharField(max_length=200)
    unit_of_measurement = models.CharField(max_length=50)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    line_total = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    notes = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ['id']

    def save(self, *args, **kwargs):
        self.line_total = (Decimal(self.quantity) * Decimal(self.unit_price)).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.product_name} ({self.quantity} x {self.unit_price})'
