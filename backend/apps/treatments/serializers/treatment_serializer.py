from rest_framework import serializers
from apps.treatments.models import Treatment, SchedulingMode

class TreatmentSerializer(serializers.ModelSerializer):
    medication_name = serializers.CharField(source='medication.commercial_name', read_only=True)
    medication_principle = serializers.CharField(         
        source='medication.active_principle',
        read_only=True,
        allow_null=True,
    )
    interactions = serializers.SerializerMethodField()
    
    class Meta:
        model = Treatment
        fields = [
            'id', 'profile', 'medication', 'medication_name', 'medication_principle', 'custom_medication_name',
            'source_document', 'prescribing_doctor_name', 'administration_route',
            'dosage_instruction', 'interval_minutes', 'specific_times', 'is_prn',
            'scheduling_mode', 'tolerance_window_minutes', 'start_datetime',
            'end_datetime', 'inventory_total_units', 'inventory_remaining_units',
            'units_per_dose', 'inventory_alert_threshold', 'status',
            'created_at', 'updated_at', 'interactions',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'interactions']
    

    def validate(self, data):
        scheduling_mode = data.get('scheduling_mode', self.instance.scheduling_mode if self.instance else None)

        specific_times = data.get('specific_times', self.instance.specific_times if self.instance else None)
        
        interval_minutes = data.get('interval_minutes', self.instance.interval_minutes if self.instance else None)

        if scheduling_mode == SchedulingMode.HORARIO_FIXO:
            if not specific_times:
                raise serializers.ValidationError(
                    {"specific_times": "Horários específicos são obrigatórios para o modo HORARIO_FIXO."}
                )
        elif scheduling_mode == SchedulingMode.A_PARTIR_ULTIMA_DOSE:
            if not interval_minutes:
                raise serializers.ValidationError(
                    {"interval_minutes": "Intervalo em minutos é obrigatório para o modo A_PARTIR_ULTIMA_DOSE."}
                )

        # Verifica se start_datetime é anterior a end_datetime (se end existir)
        start = data.get('start_datetime')
        end = data.get('end_datetime')
        if start and end and start > end:
            raise serializers.ValidationError(
                {"end_datetime": "A data de término deve ser posterior à data de início."}
            )

        return data
    
    
    def get_interactions(self, obj):
        """Retorna os alertas locais. Vazio para listagens."""
        return getattr(obj, 'local_interactions', [])