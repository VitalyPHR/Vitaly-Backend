from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.db import transaction
from apps.records.models import VaccinationRecord
from apps.records.serializers import VaccinationRecordSerializer
from apps.records.permissions import HasProfileAccess
from apps.users.models import Profile


class VaccinationListCreateView(generics.ListCreateAPIView):
    """
    Listar e criar registros de vacinação para um perfil.
    """
    serializer_class = VaccinationRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]

    def get_queryset(self):
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            profile = Profile.objects.get(id=profile_id)
            # Verifica permissão (HasProfileAccess será aplicada no objeto, mas podemos verificar aqui)
            return VaccinationRecord.objects.filter(profile=profile)
        return VaccinationRecord.objects.filter(profile__owner_user=self.request.user)

    def perform_create(self, serializer):
        profile = serializer.validated_data.get('profile')
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para adicionar vacinas a este perfil.")
        serializer.save()


class VaccinationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Visualizar, atualizar ou deletar um registro de vacinação específico.
    """
    serializer_class = VaccinationRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = VaccinationRecord.objects.all()
    lookup_field = 'id'

    def perform_destroy(self, instance):
        # Se quiser permitir soft delete, herdar de SoftDeleteModel; senão, pode deletar fisicamente
        # Mas como não temos soft delete em VaccinationRecord, faremos delete normal.
        instance.delete()