import uuid
from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.conf import settings
from common.models import SoftDeleteModel



class StatusTreatments(models.TextChoices):
    ATIVO = 'ATIVO', 'Ativo'
    PAUSADO = 'PAUSADO', 'Pausado'
    CONCLUIDO = 'CONCLUIDO', 'Concluído'


class SchedulingMode(models.TextChoices):
    HORARIO_FIXO = 'HORARIO_FIXO', 'Horário Fixo'
    A_PARTIR_ULTIMA_DOSE = 'A_PARTIR_ULTIMA_DOSE', 'A Partir da Última Dose'


class Treatment(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='treatments')
    medication = models.ForeignKey('MedicationsCatalog', on_delete=models.SET_NULL, null=True, blank=True, db_column='medication_id', related_name='treatments')
    custom_medication_name = models.CharField(max_length=255, null=True, blank=True)
    source_document = models.ForeignKey('records.MedicalDocument', on_delete=models.SET_NULL, null=True, blank=True, db_column='source_document_id', related_name='treatments')
    prescribing_doctor_name = models.CharField(max_length=255, null=True, blank=True)
    administration_route = models.CharField(max_length=50, null=True, blank=True)
    dosage_instruction = models.CharField(max_length=255)
    interval_minutes = models.IntegerField(null=True, blank=True)
    specific_times = ArrayField(models.TimeField(), null=True, blank=True) # TIME[] do PG
    is_prn = models.BooleanField(default=False)
    scheduling_mode = models.CharField(max_length=50, choices=SchedulingMode.choices, default=SchedulingMode.HORARIO_FIXO)
    tolerance_window_minutes = models.IntegerField(default=120)
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField(null=True, blank=True)
    inventory_total_units = models.IntegerField(null=True, blank=True)
    inventory_remaining_units = models.IntegerField(null=True, blank=True)
    units_per_dose = models.DecimalField(max_digits=6, decimal_places=2, default=1.00)
    inventory_alert_threshold = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=StatusTreatments.choices, default=StatusTreatments.ATIVO)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'treatments'
        indexes = [
            models.Index(fields=['profile', 'status'], name='idx_treatments_prof_status'),
            models.Index(fields=['profile'], name='idx_treatments_prof_active', condition=models.Q(status='ATIVO')),
        ]

    def delete(self, using=None, keep_parents=False):
        # Soft delete todos os schedules associados
        for schedule in self.schedules.all():
            schedule.delete()
        super().delete(using=using, keep_parents=keep_parents)
    
    
    def __str__(self):
        return f"{self.medication or self.custom_medication_name} - {self.profile}"