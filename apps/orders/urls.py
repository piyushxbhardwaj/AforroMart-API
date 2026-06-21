from django.urls import path
from apps.orders.views import OrderCreateView

urlpatterns = [
    path('', OrderCreateView.as_view(), name='order_create'),
]
