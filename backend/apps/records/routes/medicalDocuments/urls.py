from django.urls import path
from apps.records.views import MedicalDocumentUploadView, DocumentListView, DocumentDetailView


urlpatterns = [
    path('upload/', MedicalDocumentUploadView.as_view(), name='document-upload'),
    path('', DocumentListView.as_view(), name='document-list'),
    path('<uuid:id>/', DocumentDetailView.as_view(), name='document-detail'),
]