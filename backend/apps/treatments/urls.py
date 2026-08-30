from django.urls import path
from apps.treatments.views import TreatmentListCreateView, TreatmentDetailView

urlpatterns = [
    path('', TreatmentListCreateView.as_view(), name='treatment-list-create'),
    path('<uuid:id>', TreatmentDetailView.as_view(), name='treatment-detail'),
]