from django.urls import path
from apps.records.views.vaccination import VaccinationListCreateView, VaccinationDetailView

urlpatterns = [
    # ... outras URLs ...
    path('', VaccinationListCreateView.as_view(), name='vaccination-list-create'),
    path('<uuid:id>/', VaccinationDetailView.as_view(), name='vaccination-detail'),
]