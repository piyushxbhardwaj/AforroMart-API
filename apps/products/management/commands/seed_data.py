import random
from django.core.management.base import BaseCommand
from django.db import transaction
from faker import Faker

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


class Command(BaseCommand):
    help = "Seed database with Categories, Products, Stores, and Inventories"

    def handle(self, *args, **options):
        self.stdout.write("Truncating existing data...")
        # Clear database to avoid constraint violation under seed
        Inventory.objects.all().delete()
        Store.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        fake = Faker()

        self.stdout.write("Seeding Categories...")
        category_names = [
            "Produce", 
            "Dairy & Eggs", 
            "Bakery", 
            "Meat & Seafood", 
            "Pantry Staples", 
            "Frozen Foods", 
            "Beverages", 
            "Snacks", 
            "Household Goods", 
            "Personal Care", 
            "Baby Products", 
            "Pet Supplies"
        ]
        categories = [Category(name=name) for name in category_names]
        Category.objects.bulk_create(categories)
        categories = list(Category.objects.all())
        self.stdout.write(f"Created {len(categories)} categories.")

        self.stdout.write("Seeding Products...")
        products = []
        for i in range(1050):
            # Safe unique name generation using index suffix
            title = f"{fake.word().capitalize()} {fake.word()} #{i+1}"
            products.append(
                Product(
                    title=title,
                    description=fake.paragraph(nb_sentences=2)[:500],
                    price=round(random.uniform(1.00, 150.00), 2),
                    category=random.choice(categories)
                )
            )
        Product.objects.bulk_create(products)
        products = list(Product.objects.all())
        self.stdout.write(f"Created {len(products)} products.")

        self.stdout.write("Seeding Stores...")
        stores = []
        for i in range(25):
            stores.append(
                Store(
                    name=f"AforroMart Superstore #{i+1} ({fake.city()})",
                    location=fake.address()[:200]
                )
            )
        Store.objects.bulk_create(stores)
        stores = list(Store.objects.all())
        self.stdout.write(f"Created {len(stores)} stores.")

        self.stdout.write("Seeding Inventory entries (minimum 300 unique entries per store)...")
        inventory_items = []
        for store in stores:
            # Sample 320 products to satisfy the >=300 unique inventory entries requirement
            sampled_products = random.sample(products, k=320)
            for product in sampled_products:
                inventory_items.append(
                    Inventory(
                        store=store,
                        product=product,
                        quantity=random.randint(5, 450)
                    )
                )
        Inventory.objects.bulk_create(inventory_items)
        self.stdout.write(f"Created {len(inventory_items)} inventory entries in total.")

        self.stdout.write(self.style.SUCCESS("Successfully seeded all tables with mock data!"))
