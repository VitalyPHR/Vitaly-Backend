import uuid
from django.db import models
from django.conf import settings
from common.models import SoftDeleteModel


class StatusTreatmentSchedules(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente'
    TOMADO = 'TOMADO', 'Tomado'
    ATRASADO = 'ATRASADO', 'Atrasado'
    FALHADO = 'FALHADO', 'Falhado'

class TreatmentSchedule(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    treatment = models.ForeignKey('Treatment', on_delete=models.CASCADE, db_column='treatment_id', related_name='schedules')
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
        
        
    def __str__(self):
        return f"{self.treatment} - {self.scheduled_datetime}"