"""Tests for user registration, authentication, and role-based permissions."""

from django.test import TestCase
from django.urls import reverse
from suppliers.models import SupplierProfile
from .models import BidderProfile, User


class AccountsTests(TestCase):
    def test_bidder_registration_creates_user_and_profile(self):
        response = self.client.post(
            reverse('accounts:register_bidder'),
            {
                'full_name': 'Alice Bidder',
                'organization_name': 'Horizon Builders Ltd',
                'email': 'alice@horizon.com',
                'phone_number': '+250788111222',
                'address': 'Kigali, Rwanda',
                'password1': 'StrongPass#2026',
                'password2': 'StrongPass#2026',
            },
        )
        self.assertRedirects(response, reverse('dashboard:bidder'))
        user = User.objects.get(email='alice@horizon.com')
        self.assertEqual(user.role, User.Role.BIDDER)
        self.assertTrue(BidderProfile.objects.filter(user=user, organization_name='Horizon Builders Ltd').exists())

    def test_supplier_registration_creates_user_and_supplier_profile(self):
        response = self.client.post(
            reverse('accounts:register_supplier'),
            {
                'business_name': 'Kigali Cement Supply',
                'registration_number': 'TIN-900123',
                'contact_person': 'John Supplier',
                'email': 'sales@kigalicement.com',
                'phone_number': '+250788333444',
                'location': 'Kigali',
                'address': 'Plot 14, Industrial Zone',
                'description': 'Bulk construction materials supplier.',
                'password1': 'StrongPass#2026',
                'password2': 'StrongPass#2026',
            },
        )
        self.assertRedirects(response, reverse('dashboard:supplier'))
        user = User.objects.get(email='sales@kigalicement.com')
        self.assertEqual(user.role, User.Role.SUPPLIER)
        profile = SupplierProfile.objects.get(user=user)
        self.assertEqual(profile.business_name, 'Kigali Cement Supply')
        self.assertEqual(profile.verification_status, SupplierProfile.VerificationStatus.PENDING)

    def test_login_logout_and_role_permissions(self):
        bidder = User.objects.create_user(
            email='bidder@test.com',
            password='Password#123',
            full_name='Test Bidder',
            role=User.Role.BIDDER,
        )
        BidderProfile.objects.create(user=bidder, phone_number='123', address='Kigali')

        supplier_user = User.objects.create_user(
            email='supplier@test.com',
            password='Password#123',
            full_name='Test Supplier',
            role=User.Role.SUPPLIER,
        )
        SupplierProfile.objects.create(
            user=supplier_user,
            business_name='Alpha Traders',
            contact_person='Test Supplier',
            email='supplier@test.com',
            phone_number='456',
            location='Kigali',
            address='KN 5 Rd',
        )

        # Login as bidder
        login_resp = self.client.post(
            reverse('accounts:login'),
            {'email': 'bidder@test.com', 'password': 'Password#123'},
        )
        self.assertRedirects(login_resp, reverse('dashboard:index'), fetch_redirect_response=False)

        # Bidder cannot access supplier or admin dashboards
        self.assertEqual(self.client.get(reverse('dashboard:supplier')).status_code, 403)
        self.assertEqual(self.client.get(reverse('products:supplier_create')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:admin')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:bidder')).status_code, 200)

        # Logout and login as supplier
        self.client.post(reverse('accounts:logout'))
        self.client.post(
            reverse('accounts:login'),
            {'email': 'supplier@test.com', 'password': 'Password#123'},
        )
        self.assertEqual(self.client.get(reverse('dashboard:bidder')).status_code, 403)
        self.assertEqual(self.client.get(reverse('quotations:rfq_create')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:supplier')).status_code, 200)
