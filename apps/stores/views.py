from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.stores.models import Store, Inventory
from apps.stores.serializers import StoreInventorySerializer
from drf_spectacular.utils import extend_schema


class StoreInventoryView(APIView):
    """
    API endpoint to list inventory of a specific store.
    Uses select_related to optimize N+1 queries.
    Utilizes Redis caching for rapid responses.
    """
    @extend_schema(
        responses={200: StoreInventorySerializer(many=True)},
        description="Retrieve the complete inventory of a specific store. Ordered alphabetically by product title. Capped with Redis read-through caching."
    )
    def get(self, request, store_id):
        # Validate store existence first
        if not Store.objects.filter(pk=store_id).exists():
            return Response(
                {"detail": "Store not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        cache_key = f"store_inventory:{store_id}"
        cached_data = cache.get(cache_key)
        
        if cached_data is not None:
            return Response(cached_data)

        # Optimize queries with select_related
        queryset = Inventory.objects.filter(store_id=store_id).select_related(
            'product',
            'product__category'
        ).order_by('product__title')

        serializer = StoreInventorySerializer(queryset, many=True)
        data = serializer.data

        # Cache the response for 1 hour (3600 seconds)
        cache.set(cache_key, data, timeout=3600)

        return Response(data)
