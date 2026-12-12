"""Product category, product listing, and product image models."""

from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from config.validators import validate_image_file
from suppliers.models import SupplierProfile


class ProductCategory(models.Model):
    """Administrator-managed product and service categories with optional hierarchy."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
    )
    description = models.TextField(blank=True)
    icon_class = models.CharField(
        max_length=60,
        default='bi-box-seam',
        help_text='Bootstrap Icons class name, e.g., bi-building or bi-laptop.',
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Product Categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or 'category'
            slug = base_slug
            counter = 1
            while ProductCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        if self.parent:
            return f'{self.parent.name} -> {self.name}'
        return self.name

    def get_descendant_ids(self, include_self: bool = True) -> list[int]:
        """Return active descendant category IDs for inclusive filtering."""
        ids = [self.pk] if include_self else []
        for child in self.children.filter(is_active=True):
            ids.extend(child.get_descendant_ids(include_self=True))
        return ids


class PublicProductQuerySet(models.QuerySet):
    """Custom queryset helpers for marketplace visibility."""

    def public(self):
        return self.filter(
            is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
            category__is_active=True,
            supplier__user__is_active=True,
            supplier__verification_status__in=[
                SupplierProfile.VerificationStatus.VERIFIED,
                SupplierProfile.VerificationStatus.PENDING,
            ],
        )


class Product(models.Model):
    """Product or service offered by a supplier."""

    class AvailabilityStatus(models.TextChoices):
        IN_STOCK = 'IN_STOCK', 'In Stock'
        LOW_STOCK = 'LOW_STOCK', 'Low Stock'
        OUT_OF_STOCK = 'OUT_OF_STOCK', 'Out of Stock'
        MADE_TO_ORDER = 'MADE_TO_ORDER', 'Made to Order / Service'

    class ApprovalStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    class Currency(models.TextChoices):
        RWF = 'RWF', 'RWF'
        USD = 'USD', 'USD'
        EUR = 'EUR', 'EUR'
        KES = 'KES', 'KES'
        UGX = 'UGX', 'UGX'

    supplier = models.ForeignKey(
        SupplierProfile,
        on_delete=models.CASCADE,
        related_name='products',
    )
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name='products',
    )
    name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=230, unique=True, blank=True)
    image = models.ImageField(
        upload_to='products/main/',
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    description = models.TextField()
    brand = models.CharField(max_length=120, blank=True, db_index=True)
    manufacturer = models.CharField(max_length=150, blank=True, db_index=True)
    model_number = models.CharField(max_length=120, blank=True, db_index=True)
    specifications = models.TextField(
        blank=True,
        help_text='Technical specifications (e.g., Grade: 42.5N, Weight: 50kg, Warranty: 1 Year).',
    )
    unit_of_measurement = models.CharField(
        max_length=50,
        default='unit',
        help_text='e.g., bag, unit, kg, box, meter, service',
    )
    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        db_index=True,
    )
    currency = models.CharField(
        max_length=10,
        choices=Currency.choices,
        default=Currency.RWF,
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    availability_status = models.CharField(
        max_length=20,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.IN_STOCK,
        db_index=True,
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        db_index=True,
    )
    moderation_notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    price_updated_at = models.DateTimeField(default=timezone.now)

    objects = PublicProductQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['approval_status', 'is_active', 'price']),
            models.Index(fields=['category', 'approval_status', 'is_active']),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(f'{self.name}-{self.supplier_id or ""}') or 'product'
            slug = base_slug[:210]
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug[:200]}-{counter}'
                counter += 1
            self.slug = slug

        # Update price_updated_at whenever price changes on an existing product
        if self.pk:
            previous = Product.objects.filter(pk=self.pk).values('price').first()
            if previous and previous['price'] != self.price:
                self.price_updated_at = timezone.now()
        else:
            self.price_updated_at = self.price_updated_at or timezone.now()

        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name} ({self.supplier.business_name})'

    def get_absolute_url(self):
        return reverse('products:detail', kwargs={'slug': self.slug})

    @property
    def is_publicly_visible(self) -> bool:
        return (
            self.is_active
            and self.approval_status == self.ApprovalStatus.APPROVED
            and self.category.is_active
            and self.supplier.is_operational
        )

    def parsed_specifications(self) -> list[tuple[str, str]]:
        """Parse multi-line specifications into key-value pairs where available."""
        rows = []
        for raw_line in (self.specifications or '').splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if ':' in line:
                key, value = line.split(':', 1)
                rows.append((key.strip(), value.strip()))
            else:
                rows.append(('Specification', line))
        return rows


class ProductImage(models.Model):
    """Additional gallery images for a product."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(
        upload_to='products/gallery/',
        validators=[validate_image_file],
    )
    caption = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Image for {self.product.name}'
