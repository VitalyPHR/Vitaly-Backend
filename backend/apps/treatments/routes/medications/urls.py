from django.urls import path
from apps.treatments.views import MedicationsCatalogListView

urlpatterns = [
    path('', MedicationsCatalogListView.as_view(), name='medication-list'),
]