from unittest.mock import patch
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITransactionTestCase

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order, OrderItem


class OrderAPITests(APITransactionTestCase):
    def setUp(self):
        # Create Category
        self.category = Category.objects.create(name="Produce")
        
        # Create Products
        self.product1 = Product.objects.create(
            title="Apples Fuji", price=2.99, category=self.category
        )
        self.product2 = Product.objects.create(
            title="Bananas Organic", price=1.49, category=self.category
        )
        
        # Create Store
        self.store = Store.objects.create(name="AforroMart Main", location="Delhi")
        
        # Setup Inventory
        self.inv1 = Inventory.objects.create(
            store=self.store, product=self.product1, quantity=10
        )
        self.inv2 = Inventory.objects.create(
            store=self.store, product=self.product2, quantity=5
        )
        
        self.order_url = reverse('order_create')

    @patch('apps.orders.tasks.send_order_confirmation.delay')
    def test_successful_order_creation(self, mock_celery_task):
        """
        Verify that a successful order (adequate stock) deducts stock,
        sets status to CONFIRMED, returns HTTP 201, and triggers Celery task.
        """
        payload = {
            "store_id": self.store.id,
            "items": [
                {"product_id": self.product1.id, "quantity_requested": 3},
                {"product_id": self.product2.id, "quantity_requested": 2}
            ]
        }
        
        response = self.client.post(self.order_url, payload, format='json')
        
        # Check HTTP Status code
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Check response details
        self.assertEqual(response.data['status'], 'CONFIRMED')
        
        # Verify stock deduction occurred
        self.inv1.refresh_from_db()
        self.inv2.refresh_from_db()
        self.assertEqual(self.inv1.quantity, 7)
        self.assertEqual(self.inv2.quantity, 3)
        
        # Verify Celery delay task was invoked
        mock_celery_task.assert_called_once()
        
        # Verify database entities
        order_id = response.data['id']
        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'CONFIRMED')
        self.assertEqual(order.items.count(), 2)

    @patch('apps.orders.tasks.send_order_confirmation.delay')
    def test_rejected_order_creation(self, mock_celery_task):
        """
        Verify that an order with insufficient stock creates a REJECTED order,
        does not deduct stock, returns HTTP 201 (per specs), and does NOT trigger Celery.
        """
        payload = {
            "store_id": self.store.id,
            "items": [
                {"product_id": self.product1.id, "quantity_requested": 12},  # exceeds stock (10)
                {"product_id": self.product2.id, "quantity_requested": 1}
            ]
        }
        
        response = self.client.post(self.order_url, payload, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'REJECTED')
        
        # Verify stock remains unchanged
        self.inv1.refresh_from_db()
        self.inv2.refresh_from_db()
        self.assertEqual(self.inv1.quantity, 10)
        self.assertEqual(self.inv2.quantity, 5)
        
        # Verify Celery delay task was NOT invoked
        mock_celery_task.assert_not_called()
        
        # Verify database entity status
        order_id = response.data['id']
        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'REJECTED')
