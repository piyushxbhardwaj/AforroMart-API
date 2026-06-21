from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.products.models import Category, Product


class AutocompleteAPITests(APITestCase):
    def setUp(self):
        cat = Category.objects.create(name="Fruity")
        
        # Products that match "apple" in different ways
        self.p_prefix1 = Product.objects.create(title="Apple Fuji", price=1.99, category=cat)
        self.p_prefix2 = Product.objects.create(title="Apples Green", price=1.99, category=cat)
        self.p_generic1 = Product.objects.create(title="Green Apple Pie", price=4.99, category=cat)
        self.p_generic2 = Product.objects.create(title="Sweet Pineapple", price=3.99, category=cat)
        
        # Create additional products to test the max limit constraint
        for i in range(15):
            Product.objects.create(title=f"Apple Extra #{i+1}", price=1.00, category=cat)
            
        self.suggest_url = reverse('autocomplete_suggest')

    def test_query_length_validation(self):
        """
        Verify that queries under 3 characters return HTTP 400 Bad Request.
        """
        response = self.client.get(f"{self.suggest_url}?q=ap")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)

        # 3 characters must be accepted and return 200 OK
        response = self.client.get(f"{self.suggest_url}?q=app")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_limit_of_suggestions(self):
        """
        Verify that suggest endpoint returns at most 10 suggestions.
        """
        response = self.client.get(f"{self.suggest_url}?q=apple")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 10)

    def test_prefix_matches_first(self):
        """
        Verify that products starting with the query appear before products containing it.
        """
        # Query matching "apple"
        response = self.client.get(f"{self.suggest_url}?q=apple")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        results = response.data
        
        prefix_indexes = []
        generic_indexes = []
        
        for idx, item in enumerate(results):
            title = item['title'].lower()
            if title.startswith('apple'):
                prefix_indexes.append(idx)
            elif 'apple' in title:
                generic_indexes.append(idx)
                
        # The highest index of a prefix match must be lower than the lowest index of a generic match
        if prefix_indexes and generic_indexes:
            self.assertTrue(max(prefix_indexes) < min(generic_indexes))
