"""Context processor exposing unread notification counts to templates."""

from .models import Notification


def unread_notifications(request):
    if not request.user.is_authenticated:
        return {
            'unread_notification_count': 0,
            'recent_notifications': [],
        }
    qs = Notification.objects.filter(recipient=request.user)
    return {
        'unread_notification_count': qs.filter(is_read=False).count(),
        'recent_notifications': list(qs[:5]),
    }
