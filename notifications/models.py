"""Internal notification models."""

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-app notification delivered to bidders, suppliers, and administrators."""

    class Type(models.TextChoices):
        RFQ_SUBMITTED = 'RFQ_SUBMITTED', 'RFQ Submitted'
        RFQ_RECEIVED = 'RFQ_RECEIVED', 'RFQ Received'
        QUOTATION_SUBMITTED = 'QUOTATION_SUBMITTED', 'Quotation Submitted'
        QUOTATION_RECEIVED = 'QUOTATION_RECEIVED', 'Quotation Received'
        QUOTATION_ACCEPTED = 'QUOTATION_ACCEPTED', 'Quotation Accepted'
        QUOTATION_DECLINED = 'QUOTATION_DECLINED', 'Quotation Declined'
        PRODUCT_APPROVED = 'PRODUCT_APPROVED', 'Product Approved'
        PRODUCT_REJECTED = 'PRODUCT_REJECTED', 'Product Rejected'
        SUPPLIER_VERIFIED = 'SUPPLIER_VERIFIED', 'Supplier Verified'
        SUPPLIER_STATUS = 'SUPPLIER_STATUS', 'Supplier Status Changed'
        SYSTEM = 'SYSTEM', 'System'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=30,
        choices=Type.choices,
        default=Type.SYSTEM,
        db_index=True,
    )
    link_url = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]

    def __str__(self):
        return f'{self.recipient.email}: {self.title}'
