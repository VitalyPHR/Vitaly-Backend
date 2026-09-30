from rest_framework import generics, permissions
from apps.treatments.models import Treatment, TreatmentSchedule
from apps.treatments.serializers import TreatmentSerializer, TreatmentScheduleSerializer
from apps.records.permissions import HasProfileAccess
from rest_framework.exceptions import PermissionDenied
from decimal import Decimal
from apps.treatments.services import create_treatment


class TreatmentListCreateView(generics.ListCreateAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]

    def get_queryset(self):
        # Filtra pelo perfil atual (ou por perfil passado na query)
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            return Treatment.objects.filter(profile_id=profile_id)
        return Treatment.objects.filter(profile__owner_user=self.request.user)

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


class TreatmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Treatment.objects.all()
    lookup_field = 'id'