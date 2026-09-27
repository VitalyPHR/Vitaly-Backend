from django.urls import path
from apps.treatments.views import (
    MedicationInteractionListView,
)

urlpatterns = [
    path('', MedicationInteractionListView.as_view(), name='interaction-list'),
]