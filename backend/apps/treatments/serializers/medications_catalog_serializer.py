from rest_framework import serializers
from apps.treatments.models import MedicationsCatalog

class MedicationsCatalogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicationsCatalog
        fields = ['id', 'commercial_name', 'active_principle', 'package_insert_text']