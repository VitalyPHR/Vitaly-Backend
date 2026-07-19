import uuid
from django.db import models
from django.conf import settings

class BloodTypes(models.TextChoices):
    AP = 'A+', 'A+'
    AM = 'A-', 'A-'
    BP = 'B+', 'B+'
    BM = 'B-', 'B-'
    ABP = 'AB+', 'AB+'
    ABM = 'AB-', 'AB-'
    OP = 'O+', 'O+'
    OM = 'O-', 'O-'
    DESCONHECIDO = 'DESCONHECIDO', 'Desconhecido'

class EmergencyProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.OneToOneField('records.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='emergency_profile')
    public_token = models.CharField(max_length=255, unique=True)
    blood_type = models.CharField(max_length=20, choices=BloodTypes.choices, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_organ_donor = models.BooleanField(default=False)
    allergies_list = models.TextField(null=True, blank=True)
    continuous_medications = models.TextField(null=True, blank=True)
    surgical_history = models.TextField(null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)
    chronic_conditions_list = models.TextField(null=True, blank=True)
    last_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'emergency_profiles'
        indexes = [
            models.Index(fields=['public_token'], name='idx_emerg_public_token')
        ]

class EmergencyContact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('records.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='emergency_contacts')
    contact_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=20)
    phone_secondary = models.CharField(max_length=20, null=True, blank=True)
    relationship = models.CharField(max_length=50, null=True, blank=True)
    priority_order = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'emergency_contacts'

# --- SOS Trigger System ---

class TriggerSource(models.TextChoices):
    APP_BUTTON = 'APP_BUTTON', 'Botão no App'
    WEARABLE_FALL_DETECT = 'WEARABLE_FALL_DETECT', 'Detector de Queda (Wearable)'
    VOICE_COMMAND = 'VOICE_COMMAND', 'Comando de Voz'

class StatusSosEvents(models.TextChoices):
    ALERTA_DISPARADO = 'ALERTA_DISPARADO', 'Alerta Disparado'
    SOCORRO_A_CAMINHO = 'SOCORRO_A_CAMINHO', 'Socorro a Caminho'
    RESOLVIDO = 'RESOLVIDO', 'Resolvido'
    FALSO_ALARME = 'FALSO_ALARME', 'Falso Alarme'

class SosEventsLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('records.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='sos_events')
    trigger_source = models.CharField(max_length=50, choices=TriggerSource.choices)
    event_datetime = models.DateTimeField(auto_now_add=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    accuracy_meters = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=StatusSosEvents.choices, default=StatusSosEvents.ALERTA_DISPARADO)
    resolved_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, db_column='resolved_by_user_id', related_name='resolved_sos_events')
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'sos_events_log'

class NotificationDeliveryStatus(models.TextChoices):
    ENVIADO = 'ENVIADO', 'Enviado'
    ENTREGUE = 'ENTREGUE', 'Entregue'
    FALHOU = 'FALHOU', 'Falhou'

class SosNotification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sos_event = models.ForeignKey(SosEventsLog, on_delete=models.CASCADE, db_column='sos_event_id', related_name='notifications')
    emergency_contact = models.ForeignKey(EmergencyContact, on_delete=models.SET_NULL, null=True, blank=True, db_column='emergency_contact_id', related_name='sos_notifications')
    notified_at = models.DateTimeField(auto_now_add=True)
    delivery_status = models.CharField(max_length=50, choices=NotificationDeliveryStatus.choices, default=NotificationDeliveryStatus.ENVIADO)

    class Meta:
        db_table = 'sos_notifications'