# apps/treatments/serializers/treatment_schedule_serializer.py
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules


class TreatmentScheduleSerializer(serializers.ModelSerializer):
    """
    Serializer enriquecido para listagem/retorno de doses agendadas.

    Campos derivados (read_only):
    - medication_name / custom_medication_name / dosage_instruction
        → vêm do Treatment pai, para o front renderizar sem precisar
          cruzar duas listas
    - tolerance_window_minutes
        → vem do Treatment; útil para calcular a janela de tolerância
    - status_display
        → rótulo legível ("Pendente", "Tomado", "Atrasado", "Falhado")
    - can_confirm
        → PENDENTE e dentro da janela de tolerância
    - is_late
        → PENDENTE e scheduled_datetime já passou (mesmo que ainda dentro
          da janela, é "atrasada" visualmente)
    - window_expires_at
        → scheduled + tolerance; depois disso a dose é "perdida"
    """
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    medication_name = serializers.SerializerMethodField()
    custom_medication_name = serializers.CharField(
        source='treatment.custom_medication_name', read_only=True
    )
    dosage_instruction = serializers.CharField(
        source='treatment.dosage_instruction', read_only=True
    )
    tolerance_window_minutes = serializers.IntegerField(
        source='treatment.tolerance_window_minutes', read_only=True
    )
    can_confirm = serializers.SerializerMethodField()
    is_late = serializers.SerializerMethodField()
    window_expires_at = serializers.SerializerMethodField()

    class Meta:
        model = TreatmentSchedule
        fields = [
            'id',
            'treatment',
            'scheduled_datetime',
            'taken_datetime',
            'status',
            'status_display',
            'administered_by_user',
            # Campos derivados do Treatment:
            'medication_name',
            'custom_medication_name',
            'dosage_instruction',
            'tolerance_window_minutes',
            # Derivados:
            'can_confirm',
            'is_late',
            'window_expires_at',
        ]
        read_only_fields = [
            'id', 'status_display', 'administered_by_user',
            'medication_name', 'custom_medication_name', 'dosage_instruction',
            'tolerance_window_minutes', 'can_confirm', 'is_late', 'window_expires_at',
        ]

    # ── Helpers ──────────────────────────────────────────────

    def _tolerance(self, obj) -> int:
        # Se o treatment não tiver tolerance setado, usa o padrão do model (120)
        return obj.treatment.tolerance_window_minutes or 120

    def get_medication_name(self, obj):
        if obj.treatment.medication:
            return obj.treatment.medication.commercial_name
        return obj.treatment.custom_medication_name

    def get_can_confirm(self, obj) -> bool:
        if obj.status != StatusTreatmentSchedules.PENDENTE:
            return False
        limit = obj.scheduled_datetime + timedelta(minutes=self._tolerance(obj))
        return timezone.now() <= limit

    def get_is_late(self, obj) -> bool:
        if obj.status != StatusTreatmentSchedules.PENDENTE:
            return False
        return timezone.now() > obj.scheduled_datetime

    def get_window_expires_at(self, obj):
        if obj.status != StatusTreatmentSchedules.PENDENTE:
            return None
        return obj.scheduled_datetime + timedelta(minutes=self._tolerance(obj))