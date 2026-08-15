from django.urls import path
from apps.records.views.dependents import (
    DependentListCreateView,
    DependentRetrieveUpdateDestroyView,
)



urlpatterns = [
    path('dependents/', DependentListCreateView.as_view(), name='dependent-list-create'),
    path('dependents/<uuid:pk>/', DependentRetrieveUpdateDestroyView.as_view(), name='dependent-detail'),
]