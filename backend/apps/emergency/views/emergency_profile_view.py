from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.users.models import Profile
from apps.emergency.models import EmergencyProfile
from apps.emergency.serializers import (
    EmergencyProfileSerializer,
    EmergencyProfileUpdateSerializer,
)
from apps.records.permissions import HasProfileAccess


class EmergencyProfileView(generics.RetrieveUpdateAPIView):
    """
    GET: Retorna o perfil crítico de um perfil.
    PUT/PATCH: Cria ou atualiza o perfil crítico.
    """
    serializer_class = EmergencyProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")
        emergency_profile, _ = EmergencyProfile.objects.get_or_create(profile=profile)
        return emergency_profile

    def update(self, request, *args, **kwargs):
        emergency_profile = self.get_object()
        serializer = EmergencyProfileUpdateSerializer(
            emergency_profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(EmergencyProfileSerializer(emergency_profile).data)