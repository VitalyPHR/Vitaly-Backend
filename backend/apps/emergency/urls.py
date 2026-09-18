from django.urls import path
from apps.emergency.views import (
    # perfil crítico
    EmergencyProfileView,
    EmergencyProfileTokenView,
    EmergencyProfileQRCodeView,
    
    # contatos
    EmergencyContactListCreateView,
    EmergencyContactDetailView,
)

urlpatterns = [
    
    # Perfil crítico
    path('profiles/<uuid:profile_id>/', EmergencyProfileView.as_view(), name='emergency-profile'),
    path('profiles/<uuid:profile_id>/token/', EmergencyProfileTokenView.as_view(), name='emergency-profile-token'),
    path('profiles/<uuid:profile_id>/qrcode/', EmergencyProfileQRCodeView.as_view(), name='emergency-profile-qrcode'),
    
    # Contatos
    path('profiles/<uuid:profile_id>/contacts/', EmergencyContactListCreateView.as_view(), name='emergency-contact-list-create'),
    path('contacts/<uuid:id>/', EmergencyContactDetailView.as_view(), name='emergency-contact-detail'),
]