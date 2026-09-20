from rest_framework import serializers
from apps.records.models import LabResult


class LabResultSerializer(serializers.ModelSerializer):
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)
    source_document_title = serializers.CharField(
        source='source_document.title', read_only=True, allow_null=True
    )
    is_above_reference = serializers.SerializerMethodField()
    is_below_reference = serializers.SerializerMethodField()

    class Meta:
        model = LabResult
        fields = [
            'id',
            'profile',
            'profile_name',
            'source_document',
            'source_document_title',
            'test_name',
            'result_value',
            'result_unit',
            'reference_range_low',
            'reference_range_high',
            'collected_at',
            'created_at',
            'is_above_reference',
            'is_below_reference',
        ]
        read_only_fields = ['id', 'profile', 'created_at']

    def get_is_above_reference(self, obj):
        """Indica se o resultado está acima do valor de referência."""
        if obj.reference_range_high is not None and obj.result_value is not None:
            return obj.result_value > obj.reference_range_high
        return None

    def get_is_below_reference(self, obj):
        """Indica se o resultado está abaixo do valor de referência."""
        if obj.reference_range_low is not None and obj.result_value is not None:
            return obj.result_value < obj.reference_range_low
        return None