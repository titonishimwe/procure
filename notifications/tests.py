"""Tests for internal notifications."""

from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from .models import Notification
from .services import create_notification


class NotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='notify@test.com',
            password='Pass#123',
            full_name='Notify User',
            role=User.Role.BIDDER,
        )

    def test_mark_read_and_mark_all_read(self):
        n1 = create_notification(self.user, 'Title 1', 'Body 1')
        n2 = create_notification(self.user, 'Title 2', 'Body 2')
        self.client.force_login(self.user)

        self.assertEqual(Notification.objects.filter(recipient=self.user, is_read=False).count(), 2)
        self.client.get(reverse('notifications:mark_read', kwargs={'pk': n1.pk}))
        n1.refresh_from_db()
        self.assertTrue(n1.is_read)

        self.client.post(reverse('notifications:mark_all_read'))
        n2.refresh_from_db()
        self.assertTrue(n2.is_read)
        self.assertEqual(Notification.objects.filter(recipient=self.user, is_read=False).count(), 0)
