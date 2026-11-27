from rest_framework import generics, permissions
from rest_framework.generics import get_object_or_404
from apps.treatments.models import Treatment, TreatmentSchedule, StatusTreatments
from apps.treatments.serializers import TreatmentSerializer, TreatmentScheduleSerializer
from apps.records.permissions import HasProfileAccess
from apps.users.models import Profile
from rest_framework.exceptions import PermissionDenied
from decimal import Decimal
from apps.treatments.services import create_treatment
from common.services import log_audit_action
from apps.sharing.models import AuditAction


class TreatmentListCreateView(generics.ListCreateAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]


    def get_queryset(self):
        # Base: filtra pelo perfil atual (ou por perfil passado na query)
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            profile = get_object_or_404(Profile, pk=profile_id)
            self.check_object_permissions(self.request, profile)
            queryset = Treatment.objects.filter(profile=profile)
        else:
            queryset = Treatment.objects.filter(profile__owner_user=self.request.user)

        # Filtro opcional por status
        status_param = self.request.query_params.get('status')
        if status_param:
            status_param = status_param.upper()
            valid_statuses = {choice.value for choice in StatusTreatments}
            if status_param in valid_statuses:
                queryset = queryset.filter(status=status_param)
            else:
                # Se quiser retornar 400 em status inválido, descomente:
                # from rest_framework.exceptions import ValidationError
                # raise ValidationError({'status': f'Status inválido. Use um de: {sorted(valid_statuses)}'})
                # Ou simplesmente ignora / retorna vazio:
                queryset = queryset.none()

        return queryset.order_by('pk')
    

    def perform_create(self, serializer):
        profile = serializer.validated_data.get('profile')
        if profile.owner_user != self.request.user:
            raise PermissionDenied(
                "Você não tem permissão para criar tratamentos para este perfil."
            )

        v = serializer.validated_data

        treatment = create_treatment(
            profile=profile,
            dosage_instruction=v.get('dosage_instruction'),
            start_datetime=v.get('start_datetime'),
            medication=v.get('medication'),
            custom_medication_name=v.get('custom_medication_name'),
            source_document=v.get('source_document'),
            prescribing_doctor_name=v.get('prescribing_doctor_name'),
            administration_route=v.get('administration_route'),
            interval_minutes=v.get('interval_minutes'),
            specific_times=v.get('specific_times'),
            is_prn=v.get('is_prn', False),
            scheduling_mode=v.get('scheduling_mode', 'HORARIO_FIXO'),
            tolerance_window_minutes=v.get('tolerance_window_minutes', 120),
            end_datetime=v.get('end_datetime'),
            inventory_total_units=v.get('inventory_total_units'),
            units_per_dose=v.get('units_per_dose', Decimal('1.00')),
            inventory_alert_threshold=v.get('inventory_alert_threshold'),
        )

        serializer.instance = treatment

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.CRIACAO,
            resource_type='TREATMENT',
            resource_id=treatment.id,
            request=self.request
        )


class TreatmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Treatment.objects.all()
    lookup_field = 'id'
