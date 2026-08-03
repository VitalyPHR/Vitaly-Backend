import uuid
from django.db import models
from django.conf import settings


class TriggerSource(models.TextChoices):
    APP_BUTTON = "APP_BUTTON", "Botão no App"
    WEARABLE_FALL_DETECT = "WEARABLE_FALL_DETECT", "Detector de Queda (Wearable)"
    VOICE_COMMAND = "VOICE_COMMAND", "Comando de Voz"


class StatusSosEvents(models.TextChoices):
    ALERTA_DISPARADO = "ALERTA_DISPARADO", "Alerta Disparado"
    SOCORRO_A_CAMINHO = "SOCORRO_A_CAMINHO", "Socorro a Caminho"
    RESOLVIDO = "RESOLVIDO", "Resolvido"
    FALSO_ALARME = "FALSO_ALARME", "Falso Alarme"


class SosEventsLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        "records.Profile", on_delete=models.CASCADE, db_column="profile_id", related_name="sos_events"
    )
    trigger_source = models.CharField(max_length=50, choices=TriggerSource.choices)
    event_datetime = models.DateTimeField(auto_now_add=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    accuracy_meters = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=StatusSosEvents.choices, default=StatusSosEvents.ALERTA_DISPARADO)
    resolved_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="resolved_by_user_id",
        related_name="resolved_sos_events",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "sos_events_log"
