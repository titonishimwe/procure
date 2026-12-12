"""Helper service for creating internal notifications and optional email alerts."""

from django.conf import settings
from django.core.mail import send_mail
from .models import Notification


def create_notification(
    recipient,
    title: str,
    message: str,
    notification_type: str = Notification.Type.SYSTEM,
    link_url: str = '',
    send_email: bool = False,
) -> Notification:
    """Persist an in-app notification and optionally send an email notification."""
    notification = Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        notification_type=notification_type,
        link_url=link_url,
    )
    if send_email and recipient.email:
        send_mail(
            subject=f'[Digital Procurement] {title}',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient.email],
            fail_silently=True,
        )
    return notification
