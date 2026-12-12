"""Tests for product management, moderation, search, filtering, and price comparison."""

from decimal import Decimal
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from notifications.models import Notification
from suppliers.models import SupplierProfile
from .models import Product, ProductCategory


def _make_test_image(name='test.png'):
    buf = BytesIO()
    Image.new('RGB', (40, 40), color=(20, 80, 140)).save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class ProductModuleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email='admin@test.com',
            password='AdminPass#123',
            full_name='Admin',
        )
        self.sup_user_1 = User.objects.create_user(
            email='sup1@test.com',
            password='Pass#123',
            full_name='Supplier One',
            role=User.Role.SUPPLIER,
        )
        self.sup_1 = SupplierProfile.objects.create(
            user=self.sup_user_1,
            business_name='BuildCo Supplies',
            contact_person='Supplier One',
            email='sup1@test.com',
            phone_number='111',
            location='Kigali',
            address='Kigali 1',
            verification_status=SupplierProfile.VerificationStatus.VERIFIED,
        )
        self.sup_user_2 = User.objects.create_user(
            email='sup2@test.com',
            password='Pass#123',
            full_name='Supplier Two',
            role=User.Role.SUPPLIER,
        )
        self.sup_2 = SupplierProfile.objects.create(
            user=self.sup_user_2,
            business_name='MegaHardware Ltd',
            contact_person='Supplier Two',
            email='sup2@test.com',
            phone_number='222',
            location='Huye',
            address='Huye 2',
            verification_status=SupplierProfile.VerificationStatus.VERIFIED,
        )
        self.cat = ProductCategory.objects.create(name='Construction Materials')
        self.cat_elec = ProductCategory.objects.create(name='Electrical Materials')

    def test_product_creation_approval_and_search_filtering(self):
        self.client.force_login(self.sup_user_1)
        resp = self.client.post(
            reverse('products:supplier_create'),
            {
                'name': 'Portland Cement 42.5N',
                'category': self.cat.id,
                'image': _make_test_image('cement.png'),
                'description': 'High strength 50kg bag cement.',
                'brand': 'Cimerwa',
                'manufacturer': 'Cimerwa Plc',
                'model_number': 'CEM-425',
                'specifications': 'Grade: 42.5N\nWeight: 50kg',
                'unit_of_measurement': 'bag',
                'price': '12500.00',
                'currency': 'RWF',
                'stock_quantity': 500,
                'availability_status': Product.AvailabilityStatus.IN_STOCK,
                'is_active': True,
            },
        )
        self.assertRedirects(resp, reverse('products:supplier_list'))
        product = Product.objects.get(name='Portland Cement 42.5N')
        self.assertEqual(product.approval_status, Product.ApprovalStatus.PENDING)

        # Pending product must not appear in public search
        self.client.logout()
        search_resp = self.client.get(reverse('products:list'), {'q': 'Cement'})
        self.assertNotContains(search_resp, 'Portland Cement 42.5N')

        # Admin approves product
        self.client.force_login(self.admin)
        self.client.post(
            reverse('dashboard:admin_product_moderate', kwargs={'pk': product.pk}),
            {'action': 'approve'},
        )
        product.refresh_from_db()
        self.assertEqual(product.approval_status, Product.ApprovalStatus.APPROVED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.sup_user_1,
                notification_type=Notification.Type.PRODUCT_APPROVED,
            ).exists()
        )

        # Create second approved product for search/filter/compare
        p2 = Product.objects.create(
            supplier=self.sup_2,
            category=self.cat,
            name='Portland Cement 32.5R',
            description='General purpose cement 50kg bag.',
            brand='PrimeCem',
            model_number='CEM-325',
            specifications='Grade: 32.5R\nWeight: 50kg',
            unit_of_measurement='bag',
            price=Decimal('11900.00'),
            currency='RWF',
            stock_quantity=200,
            availability_status=Product.AvailabilityStatus.IN_STOCK,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )

        self.client.logout()
        # Filter by supplier slug and verify Add to Quote button appears on product cards
        sup_filtered = self.client.get(reverse('products:list'), {'supplier': self.sup_1.slug})
        self.assertContains(sup_filtered, 'Portland Cement 42.5N')
        self.assertNotContains(sup_filtered, 'Portland Cement 32.5R')
        self.assertContains(sup_filtered, 'Add to Quote')

        # Filter by location Kigali and min/max price
        filtered = self.client.get(
            reverse('products:list'),
            {'q': 'Cement', 'location': 'Kigali', 'min_price': '12000', 'max_price': '13000'},
        )
        self.assertContains(filtered, 'Portland Cement 42.5N')
        self.assertNotContains(filtered, 'Portland Cement 32.5R')

        # Price comparison highlights lowest listed price without labeling "best product"
        self.client.get(reverse('products:compare_add', kwargs={'product_id': product.id}))
        self.client.get(reverse('products:compare_add', kwargs={'product_id': p2.id}))
        compare_resp = self.client.get(reverse('products:compare'))
        self.assertContains(compare_resp, 'Lowest Listed Price')
        self.assertContains(compare_resp, 'Inspect Specifications Carefully')
        self.assertNotContains(compare_resp, 'Best Product')

        # Export comparison CSV
        csv_resp = self.client.get(reverse('products:compare_export'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        self.assertIn('Portland Cement 42.5N', csv_resp.content.decode())

        # Product sorting & pagination
        sorted_resp = self.client.get(reverse('products:list'), {'sort': 'price_asc'})
        self.assertEqual(sorted_resp.status_code, 200)
        items = list(sorted_resp.context['page_obj'].object_list)
        self.assertEqual(items[0].id, p2.id)

        # Product edit updates price_updated_at when price changes
        old_price_dt = product.price_updated_at
        self.client.force_login(self.sup_user_1)
        edit_resp = self.client.post(
            reverse('products:supplier_edit', kwargs={'pk': product.pk}),
            {
                'name': 'Portland Cement 42.5N',
                'category': self.cat.id,
                'description': 'High strength 50kg bag cement.',
                'brand': 'Cimerwa',
                'manufacturer': 'Cimerwa Plc',
                'model_number': 'CEM-425',
                'specifications': 'Grade: 42.5N\nWeight: 50kg',
                'unit_of_measurement': 'bag',
                'price': '12100.00',
                'currency': 'RWF',
                'stock_quantity': 450,
                'availability_status': Product.AvailabilityStatus.IN_STOCK,
                'is_active': True,
            },
        )
        self.assertRedirects(edit_resp, reverse('products:supplier_list'))
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal('12100.00'))
        self.assertGreaterEqual(product.price_updated_at, old_price_dt)
