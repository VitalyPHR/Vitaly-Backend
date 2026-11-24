from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from django.db import transaction
from apps.treatments.models import Treatment, TreatmentSchedule, StatusTreatmentSchedules, StatusTreatments
from apps.treatments.serializers import ConfirmDoseSerializer, TreatmentScheduleSerializer
from apps.records.permissions import HasProfileAccess
from common.services import log_audit_action
from apps.sharing.models import AuditAction


class ConfirmDoseView(generics.GenericAPIView):
    """
    Confirma que uma dose foi tomada.
    - Valida se o schedule está pendente e dentro da janela de tolerância.
    - Atualiza o status para TOMADO, registra horário e usuário.
    - Decrementa o estoque se houver.
    """
    serializer_class = ConfirmDoseSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]

    def get_treatment(self, treatment_id):
        try:
            return Treatment.objects.select_for_update().get(id=treatment_id)
        except Treatment.DoesNotExist:
            return None

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        treatment_id = kwargs.get('treatment_id')
        treatment = self.get_treatment(treatment_id)
        if not treatment:
            return Response(
                {"detail": "Tratamento não encontrado."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Valida permissão de acesso ao perfil (HasProfileAccess)
        # O HasProfileAccess precisa de um objeto 'profile' – podemos passar o profile do tratamento
        profile = treatment.profile
        if not HasProfileAccess().has_object_permission(request, self, profile):
            raise PermissionDenied("Você não tem permissão para confirmar doses deste perfil.")

        # Tratamento deve estar ativo
        if treatment.status != StatusTreatments.ATIVO:
            return Response(
                {"detail": "Este tratamento não está ativo."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Valida o payload
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        schedule_id = serializer.validated_data['schedule_id']

        # Busca o schedule
        try:
            schedule = TreatmentSchedule.objects.select_for_update().get(
                id=schedule_id, treatment=treatment
            )
        except TreatmentSchedule.DoesNotExist:
            return Response(
                {"detail": "Schedule não encontrado para este tratamento."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Verifica se o schedule está pendente
        if schedule.status != StatusTreatmentSchedules.PENDENTE:
            return Response(
                {"detail": f"Esta dose já foi {schedule.status.lower()}."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verifica janela de tolerância (RN06)
        now = timezone.now()
        tolerance_limit = schedule.scheduled_datetime + timezone.timedelta(
            minutes=treatment.tolerance_window_minutes
        )
        if now > tolerance_limit:
            # Marca como FALHADO (perdido) e retorna erro
            schedule.status = StatusTreatmentSchedules.FALHADO
            schedule.save()
            return Response(
                {"detail": f"Dose perdida. A janela de tolerância era de {treatment.tolerance_window_minutes} minutos."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verifica estoque (RF13)
        if treatment.inventory_remaining_units is not None:
            units_needed = treatment.units_per_dose
            if treatment.inventory_remaining_units < units_needed:
                return Response(
                    {"detail": f"Estoque insuficiente. Disponível: {treatment.inventory_remaining_units}, necessário: {units_needed}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
        

        schedule.status = StatusTreatmentSchedules.TOMADO
        schedule.taken_datetime = now
        schedule.administered_by_user = request.user
        schedule.save()

        remaining = treatment.inventory_remaining_units
        if remaining is not None:
            remaining = int(remaining - units_needed)
            treatment.inventory_remaining_units = remaining
            treatment.save(update_fields=['inventory_remaining_units', 'updated_at'])

        response_serializer = TreatmentScheduleSerializer(schedule)
        response_data = response_serializer.data
        threshold = treatment.inventory_alert_threshold
        if remaining is not None and threshold is not None and remaining <= threshold:
            name = treatment.medication or treatment.custom_medication_name or 'medicamento'
            response_data['warning'] = (
                f"Estoque baixo! Restam apenas {remaining} unidades "
                f"de {name}. "
                "Considere repor o estoque."
            )

        
        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.CONFIRM_DOSE,
            resource_type='TREATMENT_SCHEDULE',
            resource_id=schedule.id,
            request=request
        )
        return Response(response_data, status=status.HTTP_200_OK)
