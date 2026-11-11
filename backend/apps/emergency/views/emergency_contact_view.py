from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.users.models import Profile
from apps.emergency.models import EmergencyContact
from apps.emergency.serializers import (
    EmergencyContactSerializer,
)
from apps.records.permissions import HasProfileAccess
from apps.sharing.models import AuditAction
from common.services import log_audit_action


class EmergencyContactListCreateView(generics.ListCreateAPIView):
    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='EMERGENCY_CONTACT',
            resource_id=None,  # Não é um recurso específico, é uma listagem
            request=self.request
        )
        return EmergencyContact.objects.filter(profile=profile).order_by('priority_order')

    def perform_create(self, serializer):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.CRIACAO,
            resource_type='EMERGENCY_CONTACT',
            resource_id=None,  # Será preenchido após a criação
            request=self.request
        )
        serializer.save(profile=profile)


class EmergencyContactDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = EmergencyContact.objects.all()
    lookup_field = 'id'

    def get_object(self):
        contact = super().get_object()
        if not HasProfileAccess().has_object_permission(self.request, self, contact.profile):
            raise PermissionDenied("Você não tem permissão para acessar este contato.")
        
        log_audit_action(
            acting_user=self.request.user,
            profile=contact.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='EMERGENCY_CONTACT',
            resource_id=contact.id,
            request=self.request
        )
        return contact