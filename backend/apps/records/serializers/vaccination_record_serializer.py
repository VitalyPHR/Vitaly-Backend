from apps.records.models import VaccinationRecord
from rest_framework import serializers
from django.utils import timezone

class VaccinationRecordSerializer(serializers.ModelSerializer):
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)
    days_until_next_dose = serializers.SerializerMethodField()
    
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
            'days_until_next_dose',
        ]
        read_only_fields = ['id', 'created_at']
    

    def get_days_until_next_dose(self, obj):
        """Calcula quantos dias faltam para a próxima dose, ou retorna None. """
        if obj.next_dose_due_at:
            today = timezone.now().date()
            delta = obj.next_dose_due_at - today
            return delta.days
        return None