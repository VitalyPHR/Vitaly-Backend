from django.urls import path
from apps.treatments.views import TreatmentListCreateView, TreatmentDetailView, ConfirmDoseView, TreatmentStockView

urlpatterns = [
    path('', TreatmentListCreateView.as_view(), name='treatment-list-create'),
    path('<uuid:id>', TreatmentDetailView.as_view(), name='treatment-detail'),
    path('<uuid:treatment_id>/confirm-dose/', ConfirmDoseView.as_view(), name='confirm-dose'),
    path('<uuid:id>/stock/', TreatmentStockView.as_view(), name='treatment-stock'),
]