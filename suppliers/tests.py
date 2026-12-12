"""Tests for supplier profiles, directory, and admin verification/suspension."""

from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from notifications.models import Notification
from .models import SupplierProfile


class SupplierTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email='admin@procure.local',
            password='AdminPass#123',
            full_name='Platform Admin',
        )
        self.supplier_user = User.objects.create_user(
            email='sup@procure.local',
            password='SuppPass#123',
            full_name='Jane Producer',
            role=User.Role.SUPPLIER,
        )
        self.supplier = SupplierProfile.objects.create(
            user=self.supplier_user,
            business_name='Rwanda Steel Ltd',
            contact_person='Jane Producer',
            email='sup@procure.local',
            phone_number='+250788000111',
            location='Kigali',
            address='Gikondo Industrial Park',
            description='Steel bars and roofing sheets.',
        )

    def test_supplier_can_edit_own_profile(self):
        self.client.force_login(self.supplier_user)
        resp = self.client.post(
            reverse('suppliers:edit_profile'),
            {
                'business_name': 'Rwanda Steel & Roofing Ltd',
                'registration_number': 'REG-442',
                'contact_person': 'Jane Producer',
                'email': 'sup@procure.local',
                'phone_number': '+250788000999',
                'location': 'Musanze',
                'address': 'Plot 9',
                'description': 'Updated business description.',
            },
        )
        self.assertRedirects(resp, reverse('suppliers:edit_profile'))
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.business_name, 'Rwanda Steel & Roofing Ltd')
        self.assertEqual(self.supplier.location, 'Musanze')

    def test_admin_can_verify_and_suspend_supplier(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse('dashboard:admin_supplier_action', kwargs={'pk': self.supplier.pk}),
            {'action': 'verify'},
        )
        self.assertRedirects(resp, reverse('dashboard:admin_suppliers'))
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.verification_status, SupplierProfile.VerificationStatus.VERIFIED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.supplier_user,
                notification_type=Notification.Type.SUPPLIER_VERIFIED,
            ).exists()
        )

        # Suspend hides supplier from public detail
        self.client.post(
            reverse('dashboard:admin_supplier_action', kwargs={'pk': self.supplier.pk}),
            {'action': 'suspend'},
        )
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.verification_status, SupplierProfile.VerificationStatus.SUSPENDED)
        self.client.logout()
        public_resp = self.client.get(self.supplier.get_absolute_url())
        self.assertEqual(public_resp.status_code, 404)
