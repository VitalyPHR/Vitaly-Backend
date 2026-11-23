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
from common.services import log_audit_action
from apps.sharing.models import AuditAction


class ProfileLinkUserView(generics.GenericAPIView):
    """
    Vincula um perfil dependente a uma conta de usuário existente (linked_user).
    Apenas o owner do perfil pode realizar esta ação.
    """
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]
    serializer_class = ProfileLinkUserSerializer
    queryset = Profile.objects.all()
    lookup_field = 'id'

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        profile = self.get_object()
        
        # Verifica se o perfil é de um dependente
        if profile.profile_type not in [ProfileTypes.DEPENDENTE_CRIANCA, ProfileTypes.DEPENDENTE_IDOSO]:
            return Response(
                {"detail": "Apenas perfis de dependentes podem ser vinculados a um usuário."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Verifica se já tem linked_user
        if profile.linked_user:
            return Response(
                {"detail": "Este perfil já está vinculado a um usuário."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = ProfileLinkUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user_id = serializer.validated_data['user_id']
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(id=user_id)
        
        # Vincula o usuário ao perfil
        profile.linked_user = user
        profile.save()

        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.VINCULAR_USUARIO,
            resource_type='PROFILE',
            resource_id=profile.id,
            request=request
        )
        
        # Retorna o perfil atualizado
        full_serializer = ProfileSerializer(profile)
        return Response(full_serializer.data, status=status.HTTP_200_OK)