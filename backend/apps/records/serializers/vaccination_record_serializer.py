from apps.records.models import VaccinationRecord
from rest_framework import serializers

class VaccinationRecordSerializer(serializers.ModelSerializer):
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)
    
    class Meta:
        model = VaccinationRecord
        fields = [
            'id',
            'profile',
            'profile_name',
            'source_document',
            'vaccine_name',
            'dose_label',
            'batch_number',
            'administered_at',
            'next_dose_due_at',
            'administered_at_location',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']