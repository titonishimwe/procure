"""Management command to seed default product categories."""

from django.core.management.base import BaseCommand
from products.models import ProductCategory

DEFAULT_CATEGORIES = [
    ('Construction Materials', 'bi-bricks', 'Cement, steel, aggregates, timber, and structural materials.'),
    ('Electronics and Computers', 'bi-laptop', 'Laptops, servers, networking gear, and peripherals.'),
    ('Office Equipment', 'bi-printer', 'Printers, scanners, projectors, and office machines.'),
    ('Furniture', 'bi-lamp', 'Office desks, chairs, shelving, and institutional furniture.'),
    ('Stationery', 'bi-journal-text', 'Paper supplies, writing instruments, and filing materials.'),
    ('Agricultural Equipment', 'bi-tree', 'Farming tools, irrigation systems, and agri-machinery.'),
    ('Medical Equipment', 'bi-heart-pulse', 'Diagnostic devices, clinic supplies, and medical consumables.'),
    ('Electrical Materials', 'bi-lightning-charge', 'Cables, switchgear, lighting, and solar equipment.'),
    ('Food and Beverages', 'bi-cup-hot', 'Bulk dry goods, packaged foods, and catering supplies.'),
    ('Vehicles and Spare Parts', 'bi-truck', 'Commercial vehicles, tires, batteries, and spare parts.'),
    ('Cleaning Materials', 'bi-droplet', 'Industrial detergents, sanitation tools, and hygiene products.'),
    ('Professional Services', 'bi-briefcase', 'Consultancy, maintenance, IT, and technical services.'),
]


class Command(BaseCommand):
    help = 'Seed the 12 default procurement product and service categories.'

    def handle(self, *args, **options):
        created_count = 0
        for name, icon_class, description in DEFAULT_CATEGORIES:
            _, created = ProductCategory.objects.get_or_create(
                name=name,
                defaults={
                    'icon_class': icon_class,
                    'description': description,
                    'is_active': True,
                },
            )
            if created:
                created_count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f'Category seeding complete. Created {created_count} new categories '
                f'(Total: {ProductCategory.objects.count()}).'
            )
        )
