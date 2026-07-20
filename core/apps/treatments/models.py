import uuid
from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.conf import settings

class MedicationsCatalog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commercial_name = models.CharField(max_length=255)
    active_principle = models.CharField(max_length=255)
    package_insert_text = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'medications_catalog'

class InteractionSeverity(models.TextChoices):
    LEVE = 'LEVE', 'Leve'
    MODERADA = 'MODERADA', 'Moderada'
    GRAVE = 'GRAVE', 'Grave'

class MedicationInteraction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    medication_a = models.ForeignKey(MedicationsCatalog, on_delete=models.CASCADE, db_column='medication_a_id', related_name='interactions_as_a')
    medication_b = models.ForeignKey(MedicationsCatalog, on_delete=models.CASCADE, db_column='medication_b_id', related_name='interactions_as_b')
    severity = models.CharField(max_length=50, choices=InteractionSeverity.choices)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'medication_interactions'
        unique_together = ('medication_a', 'medication_b')
        constraints = [
            models.CheckConstraint(check=~models.Q(medication_a=models.F('medication_b')), name='check_medication_not_equal')
        ]

# --- Treatments & Schedules ---

class StatusTreatments(models.TextChoices):
    ATIVO = 'ATIVO', 'Ativo'
    PAUSADO = 'PAUSADO', 'Pausado'
    CONCLUIDO = 'CONCLUIDO', 'Concluído'

class SchedulingMode(models.TextChoices):
    HORARIO_FIXO = 'HORARIO_FIXO', 'Horário Fixo'
    A_PARTIR_ULTIMA_DOSE = 'A_PARTIR_ULTIMA_DOSE', 'A Partir da Última Dose'

class Treatment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('records.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='treatments')
    medication = models.ForeignKey(MedicationsCatalog, on_delete=models.SET_NULL, null=True, blank=True, db_column='medication_id', related_name='treatments')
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

class StatusTreatmentSchedules(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente'
    TOMADO = 'TOMADO', 'Tomado'
    ATRASADO = 'ATRASADO', 'Atrasado'
    FALHADO = 'FALHADO', 'Falhado'

class TreatmentSchedule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    treatment = models.ForeignKey(Treatment, on_delete=models.CASCADE, db_column='treatment_id', related_name='schedules')
    scheduled_datetime = models.DateTimeField()
    taken_datetime = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=StatusTreatmentSchedules.choices, default=StatusTreatmentSchedules.PENDENTE)
    administered_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, db_column='administered_by_user_id', related_name='administered_schedules')

    class Meta:
        db_table = 'treatment_schedules'
        indexes = [
            models.Index(fields=['treatment', 'status', 'scheduled_datetime'], name='idx_sched_treat_stat_time'),
            models.Index(fields=['scheduled_datetime'], name='idx_sched_scheduled_time', condition=models.Q(status='PENDENTE')),
        ]