from rest_framework import serializers
from apps.treatments.models import MedicationsCatalog


class MedicationsCatalogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicationsCatalog
        fields = [
            'id',
            'commercial_name',
            'active_principle',
            'manufacturer',
            'presentation',
            'therapeutic_class',
            'product_type',
            'prescription_type',
            'anvisa_registration',
        ]
        read_only_fields = '__all__'