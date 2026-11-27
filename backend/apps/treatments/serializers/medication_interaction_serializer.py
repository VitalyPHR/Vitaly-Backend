from rest_framework import serializers
from apps.treatments.models import MedicationInteraction


class MedicationInteractionSerializer(serializers.ModelSerializer):
    medication_a_name = serializers.CharField(
        source='medication_a.commercial_name', read_only=True
    )
    medication_b_name = serializers.CharField(
        source='medication_b.commercial_name', read_only=True
    )
    medication_a_principle = serializers.CharField(
        source='medication_a.active_principle', read_only=True
    )
    medication_b_principle = serializers.CharField(
        source='medication_b.active_principle', read_only=True
    )

    class Meta:
        model = MedicationInteraction
        fields = [
            'id',
            'medication_a', 'medication_a_name', 'medication_a_principle',
            'medication_b', 'medication_b_name', 'medication_b_principle',
            'severity',
            'description',
        ]
        
        def get_fields(self):
            fields = super().get_fields()
            for field in fields.values():
                field.read_only = True
            return fields