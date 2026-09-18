from django.urls import path
from apps.emergency.views import (
    EmergencyProfileView,
    EmergencyContactListCreateView,
    EmergencyContactDetailView,
)

urlpatterns = [
    path('profiles/<uuid:profile_id>/', EmergencyProfileView.as_view(), name='emergency-profile'),
    path('profiles/<uuid:profile_id>/contacts/', EmergencyContactListCreateView.as_view(), name='emergency-contact-list-create'),
    path('contacts/<uuid:id>/', EmergencyContactDetailView.as_view(), name='emergency-contact-detail'),
]