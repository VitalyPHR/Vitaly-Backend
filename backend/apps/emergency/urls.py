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
from apps.emergency.views import (
    # SOS
    SosTriggerView,
    SosEventListView,
    SosEventDetailView,
    SosEventResolveView,
    SosEventNotificationsReportView,
    ExpoPushTokenRegisterView,
)

urlpatterns = [
    
    # Perfil crítico
    path('profiles/<uuid:profile_id>/', EmergencyProfileView.as_view(), name='emergency-profile'),
    path('profiles/<uuid:profile_id>/token/', EmergencyProfileTokenView.as_view(), name='emergency-profile-token'),
    path('profiles/<uuid:profile_id>/qrcode/', EmergencyProfileQRCodeView.as_view(), name='emergency-profile-qrcode'),
    
    # Contatos
    path('profiles/<uuid:profile_id>/contacts/', EmergencyContactListCreateView.as_view(), name='emergency-contact-list-create'),
    path('contacts/<uuid:id>/', EmergencyContactDetailView.as_view(), name='emergency-contact-detail'),
    
    # SOS
    path('sos/trigger/', SosTriggerView.as_view(), name='sos-trigger'),
    path('sos/events/', SosEventListView.as_view(), name='sos-event-list'),
    path('sos/events/<uuid:id>/', SosEventDetailView.as_view(), name='sos-event-detail'),
    path('sos/events/<uuid:id>/resolve/', SosEventResolveView.as_view(), name='sos-event-resolve'),
    path('sos/events/<uuid:id>/notifications/', SosEventNotificationsReportView.as_view(), name='sos-event-notifications-report'),
    path('emergency/push-tokens/', ExpoPushTokenRegisterView.as_view(), name='expo-push-token'),
]