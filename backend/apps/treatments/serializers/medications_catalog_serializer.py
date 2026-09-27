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
        
    def get_fields(self):
        """Marca todos os campos como read-only — catálogo é gerenciado via ETL/admin."""
        fields = super().get_fields()
        for field in fields.values():
            field.read_only = True
        return fields