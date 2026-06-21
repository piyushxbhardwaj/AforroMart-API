from django.db.models import Q, Case, When, Value, IntegerField, BooleanField, Subquery, OuterRef
from django.db.models.functions import Coalesce
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.products.models import Product
from apps.stores.models import Inventory
from apps.products.serializers import ProductSerializer, CategorySerializer
from apps.common.pagination import StandardResultsSetPagination
from rest_framework import serializers
from drf_spectacular.utils import extend_schema, OpenApiParameter, extend_schema_field, inline_serializer


class ProductSearchSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    inventory_quantity = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ['id', 'title', 'description', 'price', 'category', 'created_at', 'inventory_quantity']

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_inventory_quantity(self, obj):
        return getattr(obj, 'inventory_quantity', None)



class ProductSearchView(ListAPIView):
    """
    Search API across product title, description, and category.
    Supports optional category, price, store filters, relevance sorting, and pagination.
    """
    serializer_class = ProductSearchSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = Product.objects.select_related('category').all()
        params = self.request.query_params

        q = params.get('q', '').strip()
        category = params.get('category', '').strip()
        min_price = params.get('min_price', '').strip()
        max_price = params.get('max_price', '').strip()
        store_id = params.get('store_id', '').strip()
        in_stock = params.get('in_stock', '').strip()
        ordering = params.get('ordering', '').strip()

        # Keyword search across title, description, category
        if q:
            queryset = queryset.filter(
                Q(title__icontains=q) |
                Q(description__icontains=q) |
                Q(category__name__icontains=q)
            )

        # Category filter (ID or Name)
        if category:
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__name__iexact=category)

        # Price range filters
        if min_price:
            try:
                queryset = queryset.filter(price__gte=float(min_price))
            except ValueError:
                raise ValidationError({"min_price": "Must be a valid decimal number."})
        
        if max_price:
            try:
                queryset = queryset.filter(price__lte=float(max_price))
            except ValueError:
                raise ValidationError({"max_price": "Must be a valid decimal number."})

        # Store-specific inventory annotation
        if store_id:
            try:
                store_id_int = int(store_id)
                # OuterRef subquery to get inventory quantity for specific store
                inventory_sub = Inventory.objects.filter(
                    store_id=store_id_int,
                    product=OuterRef('pk')
                ).values('quantity')[:1]
                
                queryset = queryset.annotate(
                    inventory_quantity=Coalesce(Subquery(inventory_sub), Value(0))
                )
            except ValueError:
                raise ValidationError({"store_id": "Must be a valid integer."})

        # Stock validation filter
        if in_stock.lower() in ['true', '1', 'yes']:
            if store_id:
                # If store_id is provided, filter based on the annotated store quantity
                queryset = queryset.filter(inventory_quantity__gt=0)
            else:
                # If store_id not provided, filter for any store having quantity > 0
                queryset = queryset.filter(inventories__quantity__gt=0).distinct()

        # Sorting logic
        if q:
            # Annotate relevance matching score for sorting
            queryset = queryset.annotate(
                relevance_score=Case(
                    When(title__istartswith=q, then=Value(10)),
                    When(title__icontains=q, then=Value(5)),
                    When(description__icontains=q, then=Value(2)),
                    When(category__name__icontains=q, then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField()
                )
            )

        if ordering == 'price':
            queryset = queryset.order_by('price')
        elif ordering == '-price':
            queryset = queryset.order_by('-price')
        elif ordering == 'newest':
            queryset = queryset.order_by('-created_at')
        elif ordering == 'relevance' and q:
            queryset = queryset.order_by('-relevance_score', 'title')
        else:
            # Default ordering
            if q:
                queryset = queryset.order_by('-relevance_score', 'title')
            else:
                queryset = queryset.order_by('title')

        return queryset


class AutocompleteSuggestView(APIView):
    """
    Autocomplete endpoint matching prefix terms first.
    Enforces minimum length of 3 and limit of 10 matches.
    """
    @extend_schema(
        parameters=[
            OpenApiParameter(name='q', description='The search input (minimum 3 characters)', required=True, type=str)
        ],
        responses={200: inline_serializer(
            name='AutocompleteSuggestion',
            fields={
                'id': serializers.IntegerField(),
                'title': serializers.CharField()
            },
            many=True
        )},
        description="Fetch prefix-first autocomplete title suggestions for grocery items."
    )
    def get(self, request, *args, **kwargs):
        q = request.query_params.get('q', '').strip()

        if len(q) < 3:
            return Response(
                {"detail": "Search query 'q' must be at least 3 characters long."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # SQL prefix-first suggestion ordering
        suggestions = Product.objects.filter(title__icontains=q).annotate(
            is_prefix=Case(
                When(title__istartswith=q, then=Value(True)),
                default=Value(False),
                output_field=BooleanField()
            )
        ).order_by('-is_prefix', 'title')[:10]

        data = [{"id": p.id, "title": p.title} for p in suggestions]
        return Response(data, status=status.HTTP_200_OK)
