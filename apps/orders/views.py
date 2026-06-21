from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.stores.models import Store, Inventory
from apps.products.models import Product
from apps.orders.models import Order, OrderItem
from apps.orders.serializers import OrderSerializer, StoreOrderListSerializer
from apps.orders.tasks import send_order_confirmation
from django.db.models import Count
from drf_spectacular.utils import extend_schema


class OrderCreateView(APIView):
    """
    API view to create new grocery orders.
    Enforces atomic transactions, select_for_update deadlock avoidance,
    bulk database updates, and triggers asynchronous Celery tasks on commit.
    """
    @extend_schema(
        request=OrderSerializer,
        responses={201: OrderSerializer},
        description="Submit a new grocery order. Validates stock in real-time, locks records, deducts quantities, and fires Celery notification on commit."
    )
    def post(self, request, *args, **kwargs):
        serializer = OrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        store_id = serializer.validated_data['store_id']
        items_data = serializer.validated_data['items']

        if not items_data:
            raise ValidationError({"items": "Order must contain at least one item."})

        # Deduplicate and sort product IDs to prevent SQL locking deadlocks
        product_ids = sorted(list({item['product_id'] for item in items_data}))

        with transaction.atomic():
            # Validate store existence
            store = get_object_or_404(Store, pk=store_id)

            # Retrieve and lock store inventories for relevant products
            inventories = Inventory.objects.select_for_update().filter(
                store=store,
                product_id__in=product_ids
            )
            inventory_map = {inv.product_id: inv for inv in inventories}

            # Verify that all products exist in the catalog
            existing_products = Product.objects.filter(id__in=product_ids)
            existing_product_ids = set(existing_products.values_list('id', flat=True))
            missing_products = set(product_ids) - existing_product_ids
            
            if missing_products:
                raise ValidationError(
                    {"items": f"Products not found in system catalog: {list(missing_products)}"}
                )

            # Check stock availability
            sufficient_stock = True
            for item in items_data:
                p_id = item['product_id']
                requested_qty = item['quantity_requested']
                inv = inventory_map.get(p_id)
                
                # If product has no inventory row or stock is too low
                if not inv or inv.quantity < requested_qty:
                    sufficient_stock = False
                    break

            if not sufficient_stock:
                # Stock insufficient: Create order as REJECTED
                order = Order.objects.create(store=store, status='REJECTED')
                
                # Bulk create the requested items
                order_items = [
                    OrderItem(
                        order=order,
                        product_id=item['product_id'],
                        quantity_requested=item['quantity_requested']
                    )
                    for item in items_data
                ]
                OrderItem.objects.bulk_create(order_items)
                
                # Return the order details with 201 status per specifications
                response_serializer = OrderSerializer(order)
                return Response(response_serializer.data, status=status.HTTP_201_CREATED)

            # Stock is sufficient: Create order as CONFIRMED
            order = Order.objects.create(store=store, status='CONFIRMED')
            
            order_items = []
            inventory_updates = []
            
            for item in items_data:
                p_id = item['product_id']
                requested_qty = item['quantity_requested']
                inv = inventory_map[p_id]
                
                # Deduct inventory stock
                inv.quantity -= requested_qty
                inventory_updates.append(inv)
                
                order_items.append(
                    OrderItem(
                        order=order,
                        product_id=p_id,
                        quantity_requested=requested_qty
                    )
                )

            # Write changes in bulk
            OrderItem.objects.bulk_create(order_items)
            Inventory.objects.bulk_update(inventory_updates, ['quantity'])

            # Register async confirmation dispatch once transaction commits successfully
            transaction.on_commit(
                lambda: send_order_confirmation.delay(order.id)
            )

            response_serializer = OrderSerializer(order)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class StoreOrdersListView(ListAPIView):
    """
    Lists orders of a specific store.
    Utilizes Count annotations to count items in one query, preventing N+1 problems.
    """
    serializer_class = StoreOrderListSerializer

    def list(self, request, *args, **kwargs):
        store_id = self.kwargs.get('store_id')
        # Validate store existence before fetching orders
        get_object_or_404(Store, pk=store_id)
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        store_id = self.kwargs.get('store_id')
        return Order.objects.filter(store_id=store_id).annotate(
            total_items=Count('items')
        ).order_by('-created_at')
