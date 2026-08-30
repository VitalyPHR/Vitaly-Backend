from apps.records.models import VaccinationRecord
from rest_framework import serializers

class VaccinationRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = VaccinationRecord
        fields = '__all__'
        read_only_fields = ['id', 'created_at']