from rest_framework import serializers
from apps.records.models import LabResult


class LabResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabResult
        fields = '__all__'
        read_only_fields = ['id', 'created_at']