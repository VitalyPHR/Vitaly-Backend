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


class ProfileMeView(generics.RetrieveUpdateAPIView):
    """
    Visualizar e atualizar o perfil titular do usuário logado.
    """
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        """Retorna o perfil TITULAR do usuário logado."""
        try:
            profile = Profile.objects.get(
                owner_user=self.request.user,
                profile_type=ProfileTypes.TITULAR
            )
            return profile
        except Profile.DoesNotExist:
            raise NotFound("Perfil titular não encontrado.")

    def update(self, request, *args, **kwargs):
        """
        Atualiza o perfil titular (campos editáveis).
        """
        profile = self.get_object()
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