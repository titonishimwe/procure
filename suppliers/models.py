"""Supplier business profile models."""

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from config.validators import validate_document_file, validate_image_file


class SupplierProfile(models.Model):
    """Business profile for a Producer / Supplier account."""

    class VerificationStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Verification'
        VERIFIED = 'VERIFIED', 'Verified'
        SUSPENDED = 'SUSPENDED', 'Suspended'
        DEACTIVATED = 'DEACTIVATED', 'Deactivated'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='supplier_profile',
    )
    business_name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    registration_number = models.CharField(
        max_length=100,
        blank=True,
        help_text='Official business or tax registration number (where applicable).',
    )
    contact_person = models.CharField(max_length=150)
    email = models.EmailField()
    phone_number = models.CharField(max_length=30)
    location = models.CharField(max_length=150, db_index=True, help_text='City / Region / Country')
    address = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    logo = models.ImageField(
        upload_to='suppliers/logos/',
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    registration_certificate = models.FileField(
        upload_to='suppliers/certificates/',
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    is_featured = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured', '-created_at']
        indexes = [
            models.Index(fields=['verification_status', 'location']),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.business_name) or 'supplier'
            slug = base_slug
            counter = 1
            while SupplierProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.business_name

    def get_absolute_url(self):
        return reverse('suppliers:detail', kwargs={'slug': self.slug})

    @property
    def is_verified(self) -> bool:
        return self.verification_status == self.VerificationStatus.VERIFIED

    @property
    def is_operational(self) -> bool:
        return (
            self.user.is_active
            and self.verification_status in {
                self.VerificationStatus.PENDING,
                self.VerificationStatus.VERIFIED,
            }
        )
