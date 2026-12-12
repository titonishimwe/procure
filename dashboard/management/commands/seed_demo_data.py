"""Management command to populate realistic sample procurement data for local exploration."""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw
from accounts.models import BidderProfile, User
from notifications.models import Notification
from notifications.services import create_notification
from products.models import Product, ProductCategory
from quotations.models import Quotation, QuotationItem, RFQ, RFQItem
from suppliers.models import SupplierProfile


def _create_sample_image(filename: str, bg_rgb: tuple[int, int, int], label: str) -> ContentFile:
    """Generate a clean PNG image in memory for demo logos and products."""
    img = Image.new('RGB', (480, 320), color=bg_rgb)
    draw = ImageDraw.Draw(img)
    # Subtle geometric accent band
    accent = (min(bg_rgb[0] + 35, 255), min(bg_rgb[1] + 35, 255), min(bg_rgb[2] + 35, 255))
    draw.rectangle([0, 240, 480, 320], fill=accent)
    draw.rectangle([28, 28, 452, 292], outline=(255, 255, 255), width=3)
    draw.text((48, 140), label[:32], fill=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=filename)


class Command(BaseCommand):
    help = 'Populate the database with realistic demo users, suppliers, products, RFQs, and quotations.'

    @transaction.atomic
    def handle(self, *args, **options):
        call_command('seed_categories')

        # 1. Platform Admin
        admin_user, admin_created = User.objects.get_or_create(
            email='admin@procure.local',
            defaults={
                'full_name': 'Platform Administrator',
                'phone_number': '+250788000001',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if admin_created:
            admin_user.set_password('AdminPass123!')
            admin_user.save()

        # 2. Bidders
        bidders_spec = [
            {
                'email': 'procurement@horizonbuilders.rw',
                'full_name': 'Alice Mukamana',
                'org': 'Horizon Builders Ltd',
                'phone': '+250788101101',
                'address': 'KN 12 Ave, Nyarugenge, Kigali',
            },
            {
                'email': 'tenders@apexengineering.rw',
                'full_name': 'Eric Ndayisaba',
                'org': 'Apex Civil Engineering',
                'phone': '+250788202202',
                'address': 'Huye Main Road, Southern Province',
            },
            {
                'email': 'buyer@kigalihospital.rw',
                'full_name': 'Dr. Claire Uwimana',
                'org': 'Kigali Central Clinic',
                'phone': '+250788303303',
                'address': 'KG 7 Ave, Gasabo, Kigali',
            },
        ]
        bidders = {}
        for item in bidders_spec:
            user, created = User.objects.get_or_create(
                email=item['email'],
                defaults={
                    'full_name': item['full_name'],
                    'phone_number': item['phone'],
                    'role': User.Role.BIDDER,
                },
            )
            if created:
                user.set_password('BidderPass123!')
                user.save()
            BidderProfile.objects.get_or_create(
                user=user,
                defaults={
                    'organization_name': item['org'],
                    'phone_number': item['phone'],
                    'address': item['address'],
                },
            )
            bidders[item['email']] = user

        # 3. Suppliers
        suppliers_spec = [
            {
                'email': 'sales@cimerwadistributors.rw',
                'contact': 'Jean Paul Habimana',
                'business': 'Cimerwa Direct Distributors',
                'reg': 'TIN-102938475',
                'phone': '+250788401401',
                'location': 'Kigali',
                'address': 'Plot 22, Gikondo Industrial Park, Kigali',
                'desc': 'Authorized wholesale distributor of Portland cement, structural aggregates, and masonry materials.',
                'status': SupplierProfile.VerificationStatus.VERIFIED,
                'featured': True,
                'color': (15, 41, 66),
            },
            {
                'email': 'orders@kigalisteel.rw',
                'contact': 'Patrick Mugisha',
                'business': 'Kigali Steel & Hardware Ltd',
                'reg': 'TIN-204958112',
                'phone': '+250788402402',
                'location': 'Kigali',
                'address': 'Plot 8, Masoro Free Trade Zone, Kigali',
                'desc': 'Manufacturer and wholesale supplier of reinforced steel bars, cement, and industrial hardware.',
                'status': SupplierProfile.VerificationStatus.VERIFIED,
                'featured': True,
                'color': (25, 135, 84),
            },
            {
                'email': 'info@technovaltd.rw',
                'contact': 'Diane Ingabire',
                'business': 'TechNova Computers & Office',
                'reg': 'TIN-309485712',
                'phone': '+250788403403',
                'location': 'Kigali',
                'address': 'CHIC Building, 2nd Floor, Kigali',
                'desc': 'Enterprise laptops, networking hardware, printers, and IT infrastructure solutions.',
                'status': SupplierProfile.VerificationStatus.VERIFIED,
                'featured': True,
                'color': (30, 64, 175),
            },
            {
                'email': 'supply@greenvalleyagri.rw',
                'contact': 'Samuel Nkurunziza',
                'business': 'GreenValley Agri-Supply',
                'reg': 'TIN-405912334',
                'phone': '+250788404404',
                'location': 'Musanze',
                'address': 'Musanze Commercial Center, Northern Province',
                'desc': 'Drip irrigation kits, water pumps, greenhouses, and agricultural machinery.',
                'status': SupplierProfile.VerificationStatus.VERIFIED,
                'featured': True,
                'color': (21, 128, 61),
            },
            {
                'email': 'care@mediquiprwanda.rw',
                'contact': 'Grace Nyirahabimana',
                'business': 'MediQuip Rwanda Ltd',
                'reg': 'TIN-508172634',
                'phone': '+250788405405',
                'location': 'Kigali',
                'address': 'Remera, KG 11 Ave, Kigali',
                'desc': 'Certified medical diagnostic monitors, clinic beds, sterilization units, and consumables.',
                'status': SupplierProfile.VerificationStatus.VERIFIED,
                'featured': False,
                'color': (14, 116, 144),
            },
            {
                'email': 'hello@sunriseoffice.rw',
                'contact': 'Emmanuel Bizimana',
                'business': 'Sunrise Furniture & Stationery',
                'reg': 'TIN-609182736',
                'phone': '+250788406406',
                'location': 'Rubavu',
                'address': 'Gisenyi Town Center, Rubavu',
                'desc': 'Ergonomic office seating, executive desks, and bulk corporate stationery.',
                'status': SupplierProfile.VerificationStatus.PENDING,
                'featured': False,
                'color': (124, 45, 18),
            },
        ]
        suppliers = {}
        for item in suppliers_spec:
            user, created = User.objects.get_or_create(
                email=item['email'],
                defaults={
                    'full_name': item['contact'],
                    'phone_number': item['phone'],
                    'role': User.Role.SUPPLIER,
                },
            )
            if created:
                user.set_password('SupplierPass123!')
                user.save()
            profile, p_created = SupplierProfile.objects.get_or_create(
                user=user,
                defaults={
                    'business_name': item['business'],
                    'registration_number': item['reg'],
                    'contact_person': item['contact'],
                    'email': item['email'],
                    'phone_number': item['phone'],
                    'location': item['location'],
                    'address': item['address'],
                    'description': item['desc'],
                    'verification_status': item['status'],
                    'is_featured': item['featured'],
                },
            )
            if p_created and not profile.logo:
                profile.logo.save(
                    f'{profile.slug}-logo.png',
                    _create_sample_image(f'{profile.slug}-logo.png', item['color'], item['business']),
                    save=True,
                )
            suppliers[item['email']] = profile

        # 4. Categories (plus child category examples)
        cat_construction = ProductCategory.objects.get(name='Construction Materials')
        cat_electronics = ProductCategory.objects.get(name='Electronics and Computers')
        cat_office = ProductCategory.objects.get(name='Office Equipment')
        cat_furniture = ProductCategory.objects.get(name='Furniture')
        cat_agri = ProductCategory.objects.get(name='Agricultural Equipment')
        cat_medical = ProductCategory.objects.get(name='Medical Equipment')
        cat_electrical = ProductCategory.objects.get(name='Electrical Materials')

        ProductCategory.objects.get_or_create(
            name='Cement & Concrete',
            defaults={
                'parent': cat_construction,
                'icon_class': 'bi-bricks',
                'description': 'Bagged cement, ready-mix concrete, and mortar.',
            },
        )
        ProductCategory.objects.get_or_create(
            name='Laptops & Workstations',
            defaults={
                'parent': cat_electronics,
                'icon_class': 'bi-laptop',
                'description': 'Business notebooks, desktops, and workstations.',
            },
        )

        # 5. Products (including comparable listings across suppliers!)
        products_spec = [
            {
                'supplier': 'sales@cimerwadistributors.rw',
                'category': cat_construction,
                'name': 'Portland Cement 42.5N (50kg Bag)',
                'brand': 'Cimerwa',
                'manufacturer': 'Cimerwa Plc',
                'model': 'CEM-42.5N-50',
                'unit': 'bag',
                'price': Decimal('12500.00'),
                'currency': 'RWF',
                'stock': 2500,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'High-strength structural Portland cement suitable for reinforced concrete and bridge works.',
                'specs': 'Strength Class: 42.5N\nPackage Weight: 50 kg\nStandard: EN 197-1\nSetting Time: 60-90 mins',
                'color': (15, 41, 66),
            },
            {
                'supplier': 'orders@kigalisteel.rw',
                'category': cat_construction,
                'name': 'Portland Cement 42.5N (50kg Bag)',
                'brand': 'PrimeCem',
                'manufacturer': 'Prime Cement Ltd',
                'model': 'PC-425-50KG',
                'unit': 'bag',
                'price': Decimal('12300.00'),
                'currency': 'RWF',
                'stock': 1800,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'Consistent 42.5N grade cement for commercial buildings, slabs, and precast concrete.',
                'specs': 'Strength Class: 42.5N\nPackage Weight: 50 kg\nStandard: EN 197-1\nBulk Discount: Available above 500 bags',
                'color': (30, 58, 95),
            },
            {
                'supplier': 'sales@cimerwadistributors.rw',
                'category': cat_construction,
                'name': 'Portland Cement 32.5R Masonry (50kg)',
                'brand': 'Cimerwa',
                'manufacturer': 'Cimerwa Plc',
                'model': 'CEM-32.5R-50',
                'unit': 'bag',
                'price': Decimal('11600.00'),
                'currency': 'RWF',
                'stock': 1400,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'General-purpose masonry and plastering cement with smooth workability.',
                'specs': 'Strength Class: 32.5R\nPackage Weight: 50 kg\nApplication: Plastering & Bricklaying',
                'color': (51, 65, 85),
            },
            {
                'supplier': 'orders@kigalisteel.rw',
                'category': cat_construction,
                'name': 'Deformed Steel Rebar Y12 (12m Bar)',
                'brand': 'RwandaSteel',
                'manufacturer': 'Kigali Rolling Mills',
                'model': 'RB-Y12-12M',
                'unit': 'piece',
                'price': Decimal('9800.00'),
                'currency': 'RWF',
                'stock': 3200,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'High-tensile ribbed reinforcing steel bar for structural concrete columns and beams.',
                'specs': 'Diameter: 12 mm\nLength: 12 meters\nYield Strength: 500 MPa\nStandard: BS 4449',
                'color': (71, 85, 105),
            },
            {
                'supplier': 'orders@kigalisteel.rw',
                'category': cat_construction,
                'name': 'Galvanized Roofing Sheet 28 Gauge (3m)',
                'brand': 'RoofGuard',
                'manufacturer': 'Kigali Steel & Hardware',
                'model': 'RG-28G-3M',
                'unit': 'sheet',
                'price': Decimal('14500.00'),
                'currency': 'RWF',
                'stock': 950,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'Corrosion-resistant corrugated galvanized iron roofing sheet.',
                'specs': 'Thickness: 0.32 mm (28G)\nLength: 3.0 m\nCoating: Z120 Zinc',
                'color': (100, 116, 139),
            },
            {
                'supplier': 'info@technovaltd.rw',
                'category': cat_electronics,
                'name': 'ProBook 14 Business Laptop (i7 / 16GB / 512GB)',
                'brand': 'HP',
                'manufacturer': 'HP Inc.',
                'model': 'PB-440-G10',
                'unit': 'unit',
                'price': Decimal('1150000.00'),
                'currency': 'RWF',
                'stock': 45,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'Enterprise 14-inch business notebook engineered for corporate tender deployments.',
                'specs': 'Processor: Intel Core i7 13th Gen\nRAM: 16 GB DDR4\nStorage: 512 GB NVMe SSD\nWarranty: 2 Years Official',
                'color': (30, 64, 175),
            },
            {
                'supplier': 'info@technovaltd.rw',
                'category': cat_office,
                'name': 'LaserJet Pro Multifunction Network Printer',
                'brand': 'HP',
                'manufacturer': 'HP Inc.',
                'model': 'MFP-4103FDN',
                'unit': 'unit',
                'price': Decimal('640000.00'),
                'currency': 'RWF',
                'stock': 18,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'High-speed duplex print, scan, and copy laser printer for busy office teams.',
                'specs': 'Print Speed: 40 ppm\nConnectivity: Gigabit Ethernet & USB\nDuplex: Automatic',
                'color': (37, 99, 235),
            },
            {
                'supplier': 'info@technovaltd.rw',
                'category': cat_electrical,
                'name': 'Online UPS 3000VA Rack/Tower Backup',
                'brand': 'APC',
                'manufacturer': 'Schneider Electric',
                'model': 'SMC3000I',
                'unit': 'unit',
                'price': Decimal('920000.00'),
                'currency': 'RWF',
                'stock': 12,
                'avail': Product.AvailabilityStatus.LOW_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'Pure sine-wave uninterruptible power supply for servers and network racks.',
                'specs': 'Capacity: 3000VA / 2100W\nOutput Voltage: 230V\nWaveform: Pure Sine Wave',
                'color': (29, 78, 216),
            },
            {
                'supplier': 'supply@greenvalleyagri.rw',
                'category': cat_agri,
                'name': '1-Acre Drip Irrigation Complete Kit',
                'brand': 'AgroFlow',
                'manufacturer': 'GreenValley Systems',
                'model': 'AF-DRIP-1A',
                'unit': 'kit',
                'price': Decimal('780000.00'),
                'currency': 'RWF',
                'stock': 30,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'Complete water-saving drip irrigation kit including mainline pipes, emitters, and filter.',
                'specs': 'Coverage: 4,000 sqm (1 Acre)\nEmitter Spacing: 30 cm\nFilter: 120 Mesh Disc Filter',
                'color': (21, 128, 61),
            },
            {
                'supplier': 'supply@greenvalleyagri.rw',
                'category': cat_electrical,
                'name': 'Solar Water Pumping Package 1.5HP',
                'brand': 'SunPump',
                'manufacturer': 'SunPump Energy',
                'model': 'SP-1500-DC',
                'unit': 'set',
                'price': Decimal('1480000.00'),
                'currency': 'RWF',
                'stock': 10,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'DC solar submersible pump with 4x 450W monocrystalline panels and MPPT controller.',
                'specs': 'Power: 1.5 HP (1100W)\nMax Head: 85 m\nPanels Included: 4 x 450W Mono',
                'color': (22, 163, 74),
            },
            {
                'supplier': 'care@mediquiprwanda.rw',
                'category': cat_medical,
                'name': 'Multi-Parameter Patient Monitor 12-Inch',
                'brand': 'MediCore',
                'manufacturer': 'MediCore Diagnostics',
                'model': 'MC-PM12',
                'unit': 'unit',
                'price': Decimal('1950000.00'),
                'currency': 'RWF',
                'stock': 14,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': True,
                'desc': 'Hospital-grade ECG, SpO2, NIBP, respiration, and temperature patient monitor.',
                'specs': 'Display: 12.1-inch Color TFT\nParameters: ECG, SpO2, NIBP, Temp, Resp\nCertification: CE / ISO 13485',
                'color': (14, 116, 144),
            },
            {
                'supplier': 'care@mediquiprwanda.rw',
                'category': cat_medical,
                'name': '3-Crank Manual Hospital Bed with Mattress',
                'brand': 'CareLine',
                'manufacturer': 'CareLine Medical',
                'model': 'CL-HB300',
                'unit': 'unit',
                'price': Decimal('690000.00'),
                'currency': 'RWF',
                'stock': 25,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.APPROVED,
                'featured': False,
                'desc': 'Powder-coated steel inpatient hospital bed with collapsible rails and waterproof mattress.',
                'specs': 'Adjustment: Backrest, Knee-rest, Height\nLoad Capacity: 220 kg\nCastors: 4 Lockable Wheels',
                'color': (8, 145, 178),
            },
            {
                'supplier': 'hello@sunriseoffice.rw',
                'category': cat_furniture,
                'name': 'Ergonomic Mesh Executive Office Chair',
                'brand': 'ErgoSeat',
                'manufacturer': 'Sunrise Furniture',
                'model': 'ES-MESH-09',
                'unit': 'unit',
                'price': Decimal('185000.00'),
                'currency': 'RWF',
                'stock': 60,
                'avail': Product.AvailabilityStatus.IN_STOCK,
                'approval': Product.ApprovalStatus.PENDING,
                'featured': False,
                'desc': 'Breathable lumbar-support ergonomic mesh chair with tilt lock and adjustable armrests.',
                'specs': 'Backrest: Breathable Mesh\nBase: Chrome 5-Star\nWeight Rating: 135 kg',
                'color': (124, 45, 18),
            },
            {
                'supplier': 'sales@cimerwadistributors.rw',
                'category': cat_construction,
                'name': 'Washed River Construction Sand (15m3 Truck)',
                'brand': 'KigaliAggregates',
                'manufacturer': 'Local Quarry Co.',
                'model': 'SAND-15M3',
                'unit': 'truckload',
                'price': Decimal('240000.00'),
                'currency': 'RWF',
                'stock': 50,
                'avail': Product.AvailabilityStatus.MADE_TO_ORDER,
                'approval': Product.ApprovalStatus.PENDING,
                'featured': False,
                'desc': 'Clean washed river sand delivered directly to construction sites in Kigali.',
                'specs': 'Volume: 15 cubic meters\nSilt Content: < 3%\nDelivery: Within 24 hours',
                'color': (107, 114, 128),
            },
        ]

        created_products = {}
        for item in products_spec:
            sup = suppliers[item['supplier']]
            prod, p_created = Product.objects.get_or_create(
                supplier=sup,
                model_number=item['model'],
                defaults={
                    'category': item['category'],
                    'name': item['name'],
                    'description': item['desc'],
                    'brand': item['brand'],
                    'manufacturer': item['manufacturer'],
                    'specifications': item['specs'],
                    'unit_of_measurement': item['unit'],
                    'price': item['price'],
                    'currency': item['currency'],
                    'stock_quantity': item['stock'],
                    'availability_status': item['avail'],
                    'approval_status': item['approval'],
                    'is_active': True,
                    'is_featured': item['featured'],
                },
            )
            if p_created and not prod.image:
                prod.image.save(
                    f'{prod.slug}.png',
                    _create_sample_image(f'{prod.slug}.png', item['color'], item['name']),
                    save=True,
                )
            created_products[item['model']] = prod

        # 6. Sample RFQs and Quotations (only create if none exist yet)
        if not RFQ.objects.exists():
            horizon = bidders['procurement@horizonbuilders.rw']
            clinic = bidders['buyer@kigalihospital.rw']
            sup_cimerwa = suppliers['sales@cimerwadistributors.rw']
            sup_steel = suppliers['orders@kigalisteel.rw']
            sup_tech = suppliers['info@technovaltd.rw']
            sup_medi = suppliers['care@mediquiprwanda.rw']

            cement_a = created_products['CEM-42.5N-50']
            cement_b = created_products['PC-425-50KG']
            laptop = created_products['PB-440-G10']
            monitor = created_products['MC-PM12']

            # Batch RFQ to two cement suppliers with two competing quotations
            rfq_a = RFQ.objects.create(
                batch_reference='BATCH-CEMENT01',
                bidder=horizon,
                supplier=sup_cimerwa,
                delivery_location='Nyarugenge Construction Site, Kigali',
                required_delivery_date=date.today() + timedelta(days=10),
                additional_instructions='Offloading crane available on site between 08:00 and 16:00.',
                status=RFQ.Status.QUOTED,
            )
            rfq_a_item = RFQItem.objects.create(
                rfq=rfq_a,
                product=cement_a,
                quantity=200,
                unit_of_measurement='bag',
                additional_specifications='Must include batch quality certificate.',
            )
            q_a = Quotation.objects.create(
                rfq=rfq_a,
                supplier=sup_cimerwa,
                bidder=horizon,
                currency='RWF',
                delivery_cost=Decimal('45000.00'),
                tax_amount=Decimal('0.00'),
                validity_days=14,
                delivery_estimate='2-3 business days',
                terms_and_conditions='50% deposit upon PO, 50% on site delivery.',
                status=Quotation.Status.QUOTED,
            )
            QuotationItem.objects.create(
                quotation=q_a,
                rfq_item=rfq_a_item,
                product=cement_a,
                product_name=cement_a.name,
                unit_of_measurement='bag',
                quantity=200,
                unit_price=Decimal('12400.00'),
                notes='Volume discount applied for 200+ bags',
            )
            q_a.recalculate_totals()

            rfq_b = RFQ.objects.create(
                batch_reference='BATCH-CEMENT01',
                bidder=horizon,
                supplier=sup_steel,
                delivery_location='Nyarugenge Construction Site, Kigali',
                required_delivery_date=date.today() + timedelta(days=10),
                additional_instructions='Offloading crane available on site between 08:00 and 16:00.',
                status=RFQ.Status.QUOTED,
            )
            rfq_b_item = RFQItem.objects.create(
                rfq=rfq_b,
                product=cement_b,
                quantity=200,
                unit_of_measurement='bag',
                additional_specifications='Must include batch quality certificate.',
            )
            q_b = Quotation.objects.create(
                rfq=rfq_b,
                supplier=sup_steel,
                bidder=horizon,
                currency='RWF',
                delivery_cost=Decimal('60000.00'),
                tax_amount=Decimal('0.00'),
                validity_days=10,
                delivery_estimate='3-4 business days',
                terms_and_conditions='Payment within 7 days of delivery.',
                status=Quotation.Status.QUOTED,
            )
            QuotationItem.objects.create(
                quotation=q_b,
                rfq_item=rfq_b_item,
                product=cement_b,
                product_name=cement_b.name,
                unit_of_measurement='bag',
                quantity=200,
                unit_price=Decimal('12250.00'),
                notes='Fresh factory stock',
            )
            q_b.recalculate_totals()

            # Pending RFQ to TechNova
            rfq_pending = RFQ.objects.create(
                batch_reference='BATCH-IT01',
                bidder=horizon,
                supplier=sup_tech,
                delivery_location='Horizon Builders HQ, Kigali',
                required_delivery_date=date.today() + timedelta(days=14),
                additional_instructions='Please quote with 2-year warranty certificate.',
                status=RFQ.Status.PENDING,
            )
            RFQItem.objects.create(
                rfq=rfq_pending,
                product=laptop,
                quantity=10,
                unit_of_measurement='unit',
                additional_specifications='Pre-installed Windows 11 Pro.',
            )

            # Accepted RFQ & Quotation for Kigali Central Clinic
            rfq_acc = RFQ.objects.create(
                batch_reference='BATCH-MED01',
                bidder=clinic,
                supplier=sup_medi,
                delivery_location='Kigali Central Clinic, Gasabo',
                required_delivery_date=date.today() + timedelta(days=5),
                additional_instructions='Include onsite calibration and staff training.',
                status=RFQ.Status.ACCEPTED,
            )
            rfq_acc_item = RFQItem.objects.create(
                rfq=rfq_acc,
                product=monitor,
                quantity=4,
                unit_of_measurement='unit',
                additional_specifications='Include spare adult and pediatric SpO2 sensors.',
            )
            q_acc = Quotation.objects.create(
                rfq=rfq_acc,
                supplier=sup_medi,
                bidder=clinic,
                currency='RWF',
                delivery_cost=Decimal('25000.00'),
                tax_amount=Decimal('0.00'),
                validity_days=30,
                delivery_estimate='2 business days including installation',
                terms_and_conditions='2-year warranty and free initial calibration.',
                status=Quotation.Status.ACCEPTED,
            )
            QuotationItem.objects.create(
                quotation=q_acc,
                rfq_item=rfq_acc_item,
                product=monitor,
                product_name=monitor.name,
                unit_of_measurement='unit',
                quantity=4,
                unit_price=Decimal('1900000.00'),
                notes='Hospital tender pricing',
            )
            q_acc.recalculate_totals()

            # Notifications
            create_notification(
                recipient=horizon,
                title=f'Quotation Received: {q_a.reference_number}',
                message=f'{sup_cimerwa.business_name} submitted a quotation for {q_a.currency} {q_a.total_amount:,.2f}.',
                notification_type=Notification.Type.QUOTATION_RECEIVED,
                link_url=q_a.get_absolute_url(),
            )
            create_notification(
                recipient=horizon,
                title=f'Quotation Received: {q_b.reference_number}',
                message=f'{sup_steel.business_name} submitted a quotation for {q_b.currency} {q_b.total_amount:,.2f}.',
                notification_type=Notification.Type.QUOTATION_RECEIVED,
                link_url=q_b.get_absolute_url(),
            )
            create_notification(
                recipient=sup_tech.user,
                title=f'New RFQ Received: {rfq_pending.reference_number}',
                message=f'{horizon.full_name} requested a quotation for 10x {laptop.name}.',
                notification_type=Notification.Type.RFQ_RECEIVED,
                link_url=rfq_pending.get_absolute_url(),
            )
            create_notification(
                recipient=sup_medi.user,
                title=f'Quotation Accepted: {q_acc.reference_number}',
                message=f'{clinic.full_name} accepted your quotation ({q_acc.currency} {q_acc.total_amount:,.2f}).',
                notification_type=Notification.Type.QUOTATION_ACCEPTED,
                link_url=q_acc.get_absolute_url(),
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Demo data ready! Users: {User.objects.count()}, Suppliers: {SupplierProfile.objects.count()}, '
                f'Products: {Product.objects.count()}, RFQs: {RFQ.objects.count()}, Quotations: {Quotation.objects.count()}.'
            )
        )
