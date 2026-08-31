from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound
from django.db import transaction
from django.shortcuts import get_object_or_404
from apps.users.models import Profile, ProfileTypes
from apps.users.serializers.profile import (
    ProfileSerializer,
    ProfileUpdateSerializer,
    ProfileLinkUserSerializer,
)
from apps.records.permissions import IsProfileOwner, HasProfileAccess


class ProfileDetailView(generics.RetrieveUpdateAPIView):
    """
    Visualizar e atualizar um perfil específico (titular ou dependente).
    - Dono do perfil: acesso total.
    - Cuidador com GESTAO_COMPLETA: acesso total.
    - Cuidador com VISUALIZACAO: apenas leitura.
    """
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Profile.objects.all()
    lookup_field = 'id'

    def update(self, request, *args, **kwargs):
        """Atualiza o perfil (apenas campos editáveis)."""
        profile = self.get_object()
        
        # Verifica se o usuário tem permissão de escrita (IsProfileOwner ou caregiver GESTAO_COMPLETA)
        # O HasProfileAccess já garante isso, mas podemos reforçar
        if not IsProfileOwner().has_object_permission(request, self, profile):
            # Se não for owner, verifica se é cuidador com GESTAO_COMPLETA
            from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
            caregiver_link = CaregiverLink.objects.filter(
                dependent_profile=profile,
                caregiver_user=request.user,
                status=StatusCaregiver.ATIVO,
                permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA
            ).first()
            if not caregiver_link:
                raise PermissionDenied("Você não tem permissão para editar este perfil.")
        
        serializer = ProfileUpdateSerializer(
            profile,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        # Retorna o perfil completo
        full_serializer = ProfileSerializer(profile)
        return Response(full_serializer.data)