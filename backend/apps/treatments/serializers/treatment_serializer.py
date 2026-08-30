from rest_framework import serializers
from apps.treatments.models import Treatment

class TreatmentSerializer(serializers.ModelSerializer):
    medication_name = serializers.CharField(source='medication.commercial_name', read_only=True)
    
    class Meta:
        model = Treatment
        fields = [
            'id', 'profile', 'medication', 'medication_name', 'custom_medication_name',
            'source_document', 'prescribing_doctor_name', 'administration_route',
            'dosage_instruction', 'interval_minutes', 'specific_times', 'is_prn',
            'scheduling_mode', 'tolerance_window_minutes', 'start_datetime',
            'end_datetime', 'inventory_total_units', 'inventory_remaining_units',
            'units_per_dose', 'inventory_alert_threshold', 'status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']