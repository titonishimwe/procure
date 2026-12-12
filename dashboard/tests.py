"""Tests for public homepage and role dashboards."""

from django.test import TestCase
from django.urls import reverse
from accounts.models import BidderProfile, User
from products.models import ProductCategory
from suppliers.models import SupplierProfile


class DashboardAndHomeTests(TestCase):
    def test_homepage_and_admin_category_management(self):
        admin = User.objects.create_superuser(
            email='admin@home.com',
            password='Pass#123',
            full_name='Admin User',
        )
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'From Tender to Delivery. All in One.')

        self.client.force_login(admin)
        resp = self.client.post(
            reverse('dashboard:admin_categories'),
            {
                'name': 'Office Equipment',
                'description': 'Printers and scanners',
                'icon_class': 'bi-printer',
                'is_active': True,
            },
        )
        self.assertRedirects(resp, reverse('dashboard:admin_categories'))
        self.assertTrue(ProductCategory.objects.filter(name='Office Equipment').exists())
        self.assertEqual(self.client.get(reverse('dashboard:admin_reports')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:admin_settings')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:admin_users')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:admin_bidders')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:admin_rfqs')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:admin_quotations')).status_code, 200)
