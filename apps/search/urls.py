from django.urls import path
from apps.search.views import ProductSearchView, AutocompleteSuggestView

urlpatterns = [
    path('products/', ProductSearchView.as_view(), name='product_search'),
    path('suggest/', AutocompleteSuggestView.as_view(), name='autocomplete_suggest'),
]
