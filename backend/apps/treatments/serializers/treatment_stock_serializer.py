from rest_framework import serializers
from apps.treatments.models import Treatment


class TreatmentStockSerializer(serializers.ModelSerializer):
    medication_name = serializers.CharField(source='medication.commercial_name', read_only=True)
    stock_status = serializers.SerializerMethodField()

    class Meta:
        model = Treatment
        fields = [
            'id',
            'medication_name',
            'custom_medication_name',
            'inventory_total_units',
            'inventory_remaining_units',
            'inventory_alert_threshold',
            'stock_status',
        ]

    def get_stock_status(self, obj):
        if obj.inventory_remaining_units is None:
            return "sem_controle"
        if obj.inventory_alert_threshold is not None and obj.inventory_remaining_units <= obj.inventory_alert_threshold:
            return "estoque_baixo"
        if obj.inventory_remaining_units == 0:
            return "esgotado"
        return "estoque_ok"