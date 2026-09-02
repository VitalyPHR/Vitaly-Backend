from rest_framework import serializers
from apps.treatments.models import TreatmentSchedule

class TreatmentScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TreatmentSchedule
        fields = [
            'id', 'treatment', 'scheduled_datetime', 'taken_datetime',
            'status', 'administered_by_user'
        ]
        read_only_fields = ['id']