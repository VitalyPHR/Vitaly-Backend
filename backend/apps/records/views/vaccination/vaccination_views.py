from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from apps.records.models import VaccinationRecord
from apps.records.serializers import VaccinationRecordSerializer
from apps.records.permissions import HasProfileAccess
from apps.users.models import Profile


class VaccinationListCreateView(generics.ListCreateAPIView):
    """
    Listar e criar registros de vacinação para um perfil.
    Parâmetros opcionais:
    - ?profile_id=uuid (filtra por perfil)
    - ?upcoming=true (retorna apenas vacinas com next_dose_due_at >= hoje)
    - ?days=30 (retorna vacinas com próxima dose nos próximos 30 dias, se usado com upcoming)
    """
    serializer_class = VaccinationRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]

    def get_queryset(self):
        queryset = VaccinationRecord.objects.all()
        
        # Filtra por perfil, se informado
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            profile = get_object_or_404(Profile, id=profile_id)
            if not HasProfileAccess().has_object_permission(self.request, self, profile):
                raise PermissionDenied("Você não tem permissão para acessar este perfil.")
            queryset = VaccinationRecord.objects.filter(profile=profile)
        else:
            # Se não informar perfil, retorna apenas vacinas dos perfis do usuário logado
            queryset = queryset.filter(profile__owner_user=self.request.user)

        # Filtro de próximas doses (upcoming)
        upcoming = self.request.query_params.get('upcoming')
        if upcoming and upcoming.lower() == 'true':
            today = timezone.now().date()
            queryset = queryset.filter(
                next_dose_due_at__isnull=False,
                next_dose_due_at__gte=today
            )
            # Opcional: filtrar por dias (ex: ?days=30)
            days = self.request.query_params.get('days')
            if days and days.isdigit():
                limit_date = today + timezone.timedelta(days=int(days))
                queryset = queryset.filter(next_dose_due_at__lte=limit_date)

        return queryset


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