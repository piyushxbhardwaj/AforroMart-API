from rest_framework import serializers
from apps.orders.models import Order, OrderItem
from apps.products.serializers import ProductSerializer


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_id', 'quantity_requested']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    store_id = serializers.IntegerField(write_only=True)
    store = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'store', 'store_id', 'status', 'created_at', 'items']
        read_only_fields = ['id', 'status', 'created_at', 'store']


class StoreOrderListSerializer(serializers.ModelSerializer):
    total_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'status', 'created_at', 'total_items']
