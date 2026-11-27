from rest_framework import generics, permissions
from apps.users.models import Profile, ProfileTypes
from apps.users.serializers.profile import ProfileSerializer  # Crie ou use um serializer existente
from apps.records.permissions import IsProfileOwner, HasProfileAccess
from django.db import transaction
from common.services import log_audit_action
from apps.sharing.models import AuditAction
from rest_framework.exceptions import PermissionDenied


class DependentListCreateView(generics.ListCreateAPIView):
    """Listar e criar dependentes (crianças ou idosos)."""
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]

    def get_queryset(self):
        user = self.request.user
        log_audit_action(
            acting_user=user,
            profile=None,
            action=AuditAction.VISUALIZACAO,
            resource_type='DEPENDENT_LIST',
            resource_id=None,
            request=self.request
        )
        return Profile.objects.filter(
            owner_user=user,
            profile_type__in=[ProfileTypes.DEPENDENTE_CRIANCA, ProfileTypes.DEPENDENTE_IDOSO]
        )

    @transaction.atomic
    def perform_create(self, serializer):
        # Garante que o owner é o usuário logado e o tipo é dependente
        profile_type = self.request.data.get('profile_type')

        if not profile_type:
            profile_type = ProfileTypes.DEPENDENTE_CRIANCA

        serializer.save(
            owner_user=self.request.user,
            profile_type=profile_type
        )

        log_audit_action(
            acting_user=self.request.user,
            profile=serializer.instance,
            action=AuditAction.CRIACAO,
            resource_type='PROFILE',
            resource_id=serializer.instance.id,
            request=self.request
        )


class DependentRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """Visualizar, atualizar ou deletar um dependente específico."""
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Profile.objects.all()
    lookup_field = 'pk'

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        log_audit_action(
            acting_user=request.user,
            profile=self.get_object(),
            action=AuditAction.EDICAO,
            resource_type='PROFILE',
            resource_id=self.get_object().id,
            request=request
        )
        return response
    
    def destroy(self, request, *args, **kwargs):
        profile = self.get_object()
        
        if profile.owner_user != request.user:
            return PermissionDenied("Você não tem permissão para deletar este perfil.")
        
        response = super().destroy(request, *args, **kwargs)
        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.EXCLUSAO,
            resource_type='PROFILE',
            resource_id=profile.id,
            request=request
        )
        return response