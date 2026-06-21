from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.core.cache import cache

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


class InventoryAPITests(APITestCase):
    def setUp(self):
        # Clear cache before each run
        cache.clear()
        
        self.category = Category.objects.create(name="Beverages")
        
        # Create products in non-alphabetical title order
        self.product_b = Product.objects.create(title="Banana Milkshake", price=3.50, category=self.category)
        self.product_a = Product.objects.create(title="Apple Juice", price=2.00, category=self.category)
        self.product_c = Product.objects.create(title="Cherry Cola", price=1.80, category=self.category)
        
        self.store = Store.objects.create(name="AforroMart Delhi", location="Connaught Place")
        
        # Create inventory records
        Inventory.objects.create(store=self.store, product=self.product_b, quantity=50)
        Inventory.objects.create(store=self.store, product=self.product_a, quantity=100)
        Inventory.objects.create(store=self.store, product=self.product_c, quantity=30)
        
        self.inventory_url = reverse('store_inventory', kwargs={'store_id': self.store.id})

    def test_inventory_listing_and_ordering(self):
        """
        Verify that inventory API returns products sorted alphabetically by title
        and lists the required fields (product title, price, category name, quantity).
        """
        response = self.client.get(self.inventory_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.data
        self.assertEqual(len(data), 3)
        
        # Check alphabetical ordering (Apple Juice, Banana Milkshake, Cherry Cola)
        self.assertEqual(data[0]['product_title'], "Apple Juice")
        self.assertEqual(data[1]['product_title'], "Banana Milkshake")
        self.assertEqual(data[2]['product_title'], "Cherry Cola")
        
        # Check field mappings
        item = data[0]
        self.assertIn('product_title', item)
        self.assertIn('price', item)
        self.assertIn('category_name', item)
        self.assertIn('quantity', item)
        self.assertEqual(float(item['price']), 2.00)
        self.assertEqual(item['category_name'], "Beverages")
        self.assertEqual(item['quantity'], 100)

    def test_redis_caching_and_invalidation(self):
        """
        Verify that inventory requests cache data, and updates to inventory
        invalidate the cache.
        """
        cache_key = f"store_inventory:{self.store.id}"
        
        # Cache must be empty initially
        self.assertIsNone(cache.get(cache_key))
        
        # Request should populate cache
        response = self.client.get(self.inventory_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(cache.get(cache_key))
        
        # Update database quantity
        inv = Inventory.objects.get(store=self.store, product=self.product_a)
        inv.quantity = 150
        inv.save()  # Triggers signal receiver
        
        # Cache should now be empty
        self.assertIsNone(cache.get(cache_key))
