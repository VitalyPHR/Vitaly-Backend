import uuid
from django.db import models


class NotificationDeliveryStatus(models.TextChoices):
    ENVIADO = "ENVIADO", "Enviado"
    ENTREGUE = "ENTREGUE", "Entregue"
    FALHOU = "FALHOU", "Falhou"


class SosNotification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sos_event = models.ForeignKey(
        "SosEventsLog", on_delete=models.CASCADE, db_column="sos_event_id", related_name="notifications"
    )
    emergency_contact = models.ForeignKey(
        "EmergencyContact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="emergency_contact_id",
        related_name="sos_notifications",
    )
    notified_at = models.DateTimeField(auto_now_add=True)
    delivery_status = models.CharField(
        max_length=50, choices=NotificationDeliveryStatus.choices, default=NotificationDeliveryStatus.ENVIADO
    )

    class Meta:
        db_table = "sos_notifications"
