"""Tests for RFQ submission, supplier quotation response, calculations, privacy, and PDF generation."""

from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from accounts.models import BidderProfile, User
from notifications.models import Notification
from products.models import Product, ProductCategory
from suppliers.models import SupplierProfile
from .models import Quotation, RFQ


class QuotationWorkflowTests(TestCase):
    def setUp(self):
        self.bidder = User.objects.create_user(
            email='bidder@build.com',
            password='Pass#123',
            full_name='Bidder One',
            role=User.Role.BIDDER,
        )
        BidderProfile.objects.create(
            user=self.bidder,
            organization_name='Civic Works Co.',
            phone_number='0788111111',
            address='Kigali',
        )
        self.other_bidder = User.objects.create_user(
            email='other@build.com',
            password='Pass#123',
            full_name='Other Bidder',
            role=User.Role.BIDDER,
        )
        BidderProfile.objects.create(user=self.other_bidder, phone_number='0788222222', address='Huye')

        self.sup_user_1 = User.objects.create_user(
            email='sup1@supply.com',
            password='Pass#123',
            full_name='Sup One',
            role=User.Role.SUPPLIER,
        )
        self.sup_1 = SupplierProfile.objects.create(
            user=self.sup_user_1,
            business_name='Supplier A',
            contact_person='Sup One',
            email='sup1@supply.com',
            phone_number='0788333333',
            location='Kigali',
            address='Plot 1',
            verification_status=SupplierProfile.VerificationStatus.VERIFIED,
        )
        self.sup_user_2 = User.objects.create_user(
            email='sup2@supply.com',
            password='Pass#123',
            full_name='Sup Two',
            role=User.Role.SUPPLIER,
        )
        self.sup_2 = SupplierProfile.objects.create(
            user=self.sup_user_2,
            business_name='Supplier B',
            contact_person='Sup Two',
            email='sup2@supply.com',
            phone_number='0788444444',
            location='Kigali',
            address='Plot 2',
            verification_status=SupplierProfile.VerificationStatus.VERIFIED,
        )

        self.category = ProductCategory.objects.create(name='Construction Materials')
        self.prod_1 = Product.objects.create(
            supplier=self.sup_1,
            category=self.category,
            name='Portland Cement 42.5N',
            description='50kg bag',
            unit_of_measurement='bag',
            price=Decimal('12500.00'),
            currency='RWF',
            stock_quantity=500,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )
        self.prod_2 = Product.objects.create(
            supplier=self.sup_2,
            category=self.category,
            name='Portland Cement 42.5N',
            description='50kg bag',
            unit_of_measurement='bag',
            price=Decimal('12300.00'),
            currency='RWF',
            stock_quantity=400,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )

    def test_multi_supplier_rfq_quotation_calculations_privacy_and_pdf(self):
        # 1. Bidder submits multi-supplier RFQ
        self.client.force_login(self.bidder)
        delivery_date = (date.today() + timedelta(days=7)).isoformat()
        resp = self.client.post(
            reverse('quotations:rfq_create'),
            {
                'products': [self.prod_1.id, self.prod_2.id],
                'quantity': 200,
                'unit_of_measurement': 'bag',
                'additional_specifications': 'Grade 42.5N',
                'delivery_location': 'Kigali Site A',
                'required_delivery_date': delivery_date,
                'additional_instructions': 'Deliver in morning.',
            },
        )
        self.assertRedirects(resp, reverse('quotations:bidder_rfq_list'))
        self.assertEqual(RFQ.objects.count(), 2)
        rfq_1 = RFQ.objects.get(supplier=self.sup_1)
        rfq_2 = RFQ.objects.get(supplier=self.sup_2)
        self.assertEqual(rfq_1.batch_reference, rfq_2.batch_reference)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.sup_user_1,
                notification_type=Notification.Type.RFQ_RECEIVED,
            ).exists()
        )

        # 2. Unauthorized user cannot view RFQ
        self.client.force_login(self.other_bidder)
        self.assertEqual(
            self.client.get(reverse('quotations:rfq_detail', kwargs={'reference': rfq_1.reference_number})).status_code,
            403,
        )

        # 3. Supplier A cannot access Supplier B's RFQ
        self.client.force_login(self.sup_user_1)
        self.assertEqual(
            self.client.get(reverse('quotations:rfq_detail', kwargs={'reference': rfq_2.reference_number})).status_code,
            403,
        )

        # 4. Opening own RFQ marks it VIEWED
        self.assertEqual(
            self.client.get(reverse('quotations:rfq_detail', kwargs={'reference': rfq_1.reference_number})).status_code,
            200,
        )
        rfq_1.refresh_from_db()
        self.assertEqual(rfq_1.status, RFQ.Status.VIEWED)

        # 5. Supplier A submits quotation with delivery cost and tax
        quote_url = reverse('quotations:quotation_create', kwargs={'reference': rfq_1.reference_number})
        post_data = {
            'currency': 'RWF',
            'delivery_cost': '50000.00',
            'tax_amount': '100000.00',
            'validity_days': 14,
            'delivery_estimate': '3 business days',
            'terms_and_conditions': '50% upfront, 50% on delivery.',
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': str(self.prod_1.id),
            'items-0-product_name': self.prod_1.name,
            'items-0-unit_of_measurement': 'bag',
            'items-0-quantity': '200',
            'items-0-unit_price': '12400.00',
            'items-0-notes': 'Bulk discount applied',
        }
        q_resp = self.client.post(quote_url, post_data)
        quotation = Quotation.objects.get(rfq=rfq_1)
        self.assertRedirects(q_resp, quotation.get_absolute_url())
        # 200 * 12400 = 2,480,000 + 50,000 + 100,000 = 2,630,000
        self.assertEqual(quotation.subtotal, Decimal('2480000.00'))
        self.assertEqual(quotation.total_amount, Decimal('2630000.00'))
        rfq_1.refresh_from_db()
        self.assertEqual(rfq_1.status, RFQ.Status.QUOTED)

        # 6. Privacy: Other bidder and Supplier B cannot view or download Quotation PDF
        self.client.force_login(self.other_bidder)
        self.assertEqual(self.client.get(quotation.get_absolute_url()).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('quotations:quotation_pdf', kwargs={'reference': quotation.reference_number})).status_code,
            403,
        )

        # 7. Owning bidder downloads PDF and accepts quotation
        self.client.force_login(self.bidder)
        pdf_resp = self.client.get(reverse('quotations:quotation_pdf', kwargs={'reference': quotation.reference_number}))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))

        accept_resp = self.client.post(
            reverse('quotations:quotation_accept', kwargs={'reference': quotation.reference_number})
        )
        self.assertRedirects(accept_resp, quotation.get_absolute_url())
        quotation.refresh_from_db()
        rfq_1.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.ACCEPTED)
        self.assertEqual(rfq_1.status, RFQ.Status.ACCEPTED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.sup_user_1,
                notification_type=Notification.Type.QUOTATION_ACCEPTED,
            ).exists()
        )

        # 8. Quotation comparison and printable view
        compare_resp = self.client.get(
            reverse('quotations:bidder_quotation_compare'),
            {'batch': rfq_1.batch_reference},
        )
        self.assertEqual(compare_resp.status_code, 200)
        self.assertContains(compare_resp, quotation.reference_number)

        print_resp = self.client.get(
            reverse('quotations:quotation_print', kwargs={'reference': quotation.reference_number})
        )
        self.assertEqual(print_resp.status_code, 200)
        self.assertContains(print_resp, 'OFFICIAL QUOTATION')

    def test_quote_basket_add_preview_pdf_and_send_workflow(self):
        self.client.force_login(self.bidder)
        # Add two products from two different suppliers to the quote basket
        add_1 = self.client.get(reverse('quotations:quote_basket_add', kwargs={'product_id': self.prod_1.id}))
        self.assertEqual(add_1.status_code, 302)
        add_2 = self.client.get(
            reverse('quotations:quote_basket_add', kwargs={'product_id': self.prod_2.id}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(add_2.status_code, 200)
        self.assertEqual(add_2.json()['count'], 2)

        # Save quantities & delivery details -> goes to Preview (no RFQ sent yet)
        delivery_date = (date.today() + timedelta(days=5)).isoformat()
        basket_resp = self.client.post(
            reverse('quotations:quote_basket'),
            {
                f'qty_{self.prod_1.id}': '50',
                f'unit_{self.prod_1.id}': 'bag',
                f'specs_{self.prod_1.id}': 'Grade 42.5N',
                f'qty_{self.prod_2.id}': '75',
                f'unit_{self.prod_2.id}': 'bag',
                f'specs_{self.prod_2.id}': 'Fresh batch',
                'delivery_location': 'Kigali Depot',
                'required_delivery_date': delivery_date,
                'additional_instructions': 'Call before delivery.',
            },
        )
        self.assertRedirects(basket_resp, reverse('quotations:quote_basket_preview'))
        self.assertEqual(RFQ.objects.count(), 0)

        # Preview HTML and Preview PDF before sending
        preview_page = self.client.get(reverse('quotations:quote_basket_preview'))
        self.assertContains(preview_page, 'Preview Quote Request Before Sending')
        self.assertContains(preview_page, 'Supplier A')
        self.assertContains(preview_page, 'Supplier B')

        preview_pdf = self.client.get(reverse('quotations:quote_basket_preview_pdf'))
        self.assertEqual(preview_pdf.status_code, 200)
        self.assertEqual(preview_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(preview_pdf.content.startswith(b'%PDF-'))
        self.assertEqual(RFQ.objects.count(), 0)

        # Confirm & Send
        send_resp = self.client.post(reverse('quotations:quote_basket_send'))
        self.assertRedirects(send_resp, reverse('quotations:bidder_rfq_list'))
        self.assertEqual(RFQ.objects.count(), 2)

        # Submitted RFQ PDF is also downloadable
        sent_rfq = RFQ.objects.first()
        rfq_pdf = self.client.get(reverse('quotations:rfq_pdf', kwargs={'reference': sent_rfq.reference_number}))
        self.assertEqual(rfq_pdf.status_code, 200)
        self.assertEqual(rfq_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(rfq_pdf.content.startswith(b'%PDF-'))
