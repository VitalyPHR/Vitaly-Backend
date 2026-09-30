import uuid
from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.conf import settings
from common.models import SoftDeleteModel
from django.utils import timezone
from datetime import datetime, timedelta
from datetime import time as datetime_time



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
    

    def generate_schedules(self):
        """
        Gera os TreatmentSchedule com base no modo de agendamento.
        Remove schedules antigos e recria (para evitar duplicidade em updates).
        """
       
        from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules
        
        # Remove todos os schedules antigos
        self.schedules.all().delete()

        schedules = []
        start = self.start_datetime
        end = self.end_datetime

        # Se não houver end_datetime, considera apenas a primeira dose (start)
        if not end:
            end = start

        if self.scheduling_mode == SchedulingMode.HORARIO_FIXO and self.specific_times:
            # Converte os horários (strings "HH:MM") para objetos time
            time_list = []
            for t in self.specific_times:
                if isinstance(t, datetime_time):
                    # Já é um datetime.time (vindo do ArrayField do PostgreSQL)
                    time_list.append(t)
                elif isinstance(t, str):
                    # String "HH:MM" ou "HH:MM:SS" (vinda de payloads manuais)
                    for fmt in ("%H:%M", "%H:%M:%S"):
                        try:
                            time_list.append(datetime.strptime(t, fmt).time())
                            break
                        except ValueError:
                            continue
                # Ignora silenciosamente tipos inesperados

            current_day = start.date()
            while current_day <= end.date():
                for t in time_list:
                    dt = datetime.combine(current_day, t)
                    # Se start for timezone-aware, torna dt também
                    if timezone.is_aware(start):
                        dt = timezone.make_aware(dt, timezone.get_current_timezone())
                    # Verifica se está dentro do intervalo (incluindo start e end)
                    if start <= dt <= end:
                        schedules.append(TreatmentSchedule(
                            treatment=self,
                            scheduled_datetime=dt,
                            status=StatusTreatmentSchedules.PENDENTE
                        ))
                current_day += timedelta(days=1)

        elif self.scheduling_mode == SchedulingMode.A_PARTIR_ULTIMA_DOSE and self.interval_minutes:
            # Gera a primeira dose na start_datetime
            current = start
            while current < end:
                schedules.append(TreatmentSchedule(
                    treatment=self,
                    scheduled_datetime=current,
                    status=StatusTreatmentSchedules.PENDENTE
                ))
                current += timedelta(minutes=self.interval_minutes)

        # Se não houver schedules (ex: modo vazio ou sem dados), não cria nada.
        if schedules:
            TreatmentSchedule.objects.bulk_create(schedules)

        return schedules
    
    
    def __str__(self):
        return f"{self.medication or self.custom_medication_name} - {self.profile}"