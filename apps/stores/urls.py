from django.urls import path
from apps.stores.views import StoreInventoryView
from apps.orders.views import StoreOrdersListView

urlpatterns = [
    path('<int:store_id>/inventory/', StoreInventoryView.as_view(), name='store_inventory'),
    path('<int:store_id>/orders/', StoreOrdersListView.as_view(), name='store_orders'),
]
