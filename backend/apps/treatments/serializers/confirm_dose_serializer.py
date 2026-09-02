from rest_framework import serializers
from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules


class ConfirmDoseSerializer(serializers.Serializer):
    schedule_id = serializers.UUIDField(required=True)

    def validate_schedule_id(self, value):
        try:
            schedule = TreatmentSchedule.objects.get(id=value)
        except TreatmentSchedule.DoesNotExist:
            raise serializers.ValidationError("Schedule não encontrado.")
        return value