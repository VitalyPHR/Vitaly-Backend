from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.users.models import Profile
from apps.emergency.models import EmergencyContact
from apps.emergency.serializers import (
    EmergencyContactSerializer,
)
from apps.records.permissions import HasProfileAccess


class EmergencyContactListCreateView(generics.ListCreateAPIView):
    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")
        return EmergencyContact.objects.filter(profile=profile).order_by('priority_order')

    def perform_create(self, serializer):
        profile_id = self.kwargs.get('profile_id')
        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")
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
        return contact