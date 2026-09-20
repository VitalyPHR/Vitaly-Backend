from django.urls import path
from apps.records.views.lab_result import LabResultListCreateView, LabResultDetailView

urlpatterns = [
    path('', LabResultListCreateView.as_view(), name='lab-result-list-create'),
    path('<uuid:id>/', LabResultDetailView.as_view(), name='lab-result-detail'),
]