from django.urls import path
from apps.records.views.dependents import (
    DependentListCreateView,
    DependentRetrieveUpdateDestroyView,
)



urlpatterns = [
    path('', DependentListCreateView.as_view(), name='dependent-list-create'),
    path('<uuid:pk>/', DependentRetrieveUpdateDestroyView.as_view(), name='dependent-detail'),
]