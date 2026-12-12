"""Views for viewing and marking notifications as read."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from .models import Notification


@login_required
def notification_list(request):
    """Display paginated notifications for the authenticated user."""
    notifications = Notification.objects.filter(recipient=request.user)
    filter_state = request.GET.get('filter', '').strip()
    if filter_state == 'unread':
        notifications = notifications.filter(is_read=False)

    paginator = Paginator(notifications, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(
        request,
        'notifications/notification_list.html',
        {'page_obj': page_obj, 'filter_state': filter_state},
    )


@login_required
def mark_notification_read(request, pk):
    """Mark a single notification as read and optionally follow its link."""
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])

    if request.GET.get('follow') == '1' and notification.link_url:
        return redirect(notification.link_url)
    return redirect('notifications:list')


@login_required
def mark_all_read(request):
    """Mark all unread notifications for the authenticated user as read."""
    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
    return redirect('notifications:list')
