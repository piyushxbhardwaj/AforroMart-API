from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


class ProductSearchAPITests(APITestCase):
    def setUp(self):
        self.cat1 = Category.objects.create(name="Dairy")
        self.cat2 = Category.objects.create(name="Snacks")
        
        self.p1 = Product.objects.create(
            title="Fresh Whole Milk",
            description="Nutritious dairy milk",
            price=3.99,
            category=self.cat1
        )
        self.p2 = Product.objects.create(
            title="Chocolate Chips Cookie",
            description="Sweet snack biscuits",
            price=2.49,
            category=self.cat2
        )
        self.p3 = Product.objects.create(
            title="Organic Cheddar Cheese",
            description="Sharp cheese slices",
            price=5.49,
            category=self.cat1
        )
        
        self.store = Store.objects.create(name="AforroMart Mall", location="Vasant Kunj")
        Inventory.objects.create(store=self.store, product=self.p1, quantity=15)
        Inventory.objects.create(store=self.store, product=self.p2, quantity=0)  # out of stock
        # p3 is not in inventory at all for this store

        self.search_url = reverse('product_search')

    def test_keyword_search_and_pagination(self):
        """
        Verify that search keyword matches title, description, or category,
        and returned payload format contains pagination metadata.
        """
        # Search by title keyword
        response = self.client.get(f"{self.search_url}?q=Milk")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify pagination structure
        self.assertIn('count', response.data)
        self.assertIn('total_pages', response.data)
        self.assertIn('current_page', response.data)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], "Fresh Whole Milk")
        
        # Search by category name
        response = self.client.get(f"{self.search_url}?q=Snacks")
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], "Chocolate Chips Cookie")

    def test_price_filters(self):
        """
        Verify price range filters (min_price, max_price).
        """
        response = self.client.get(f"{self.search_url}?min_price=3.00&max_price=6.00")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Should return p1 (3.99) and p3 (5.49)
        self.assertEqual(response.data['count'], 2)
        titles = [item['title'] for item in response.data['results']]
        self.assertIn("Fresh Whole Milk", titles)
        self.assertIn("Organic Cheddar Cheese", titles)

    def test_store_inventory_annotation_and_in_stock_filter(self):
        """
        Verify that passing store_id includes inventory quantity,
        and in_stock filter works for specific store.
        """
        # Retrieve products with store_id annotation
        response = self.client.get(f"{self.search_url}?store_id={self.store.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        results = response.data['results']
        # Find Fresh Whole Milk (product 1)
        p1_res = next(x for x in results if x['id'] == self.p1.id)
        self.assertEqual(p1_res['inventory_quantity'], 15)
        
        # Find Chocolate Chips Cookie (product 2)
        p2_res = next(x for x in results if x['id'] == self.p2.id)
        self.assertEqual(p2_res['inventory_quantity'], 0)

        # Test in_stock filter with store_id
        response = self.client.get(f"{self.search_url}?store_id={self.store.id}&in_stock=true")
        
        # Should only return Fresh Whole Milk since Cookie is 0 and Cheese is missing (0)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], "Fresh Whole Milk")
