import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone

class UserDevice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='devices')
    device_id = models.CharField(max_length=255, unique=True)  # Identificador do dispositivo (ex: UUID)
    fingerprint_hash = models.CharField(max_length=128)        # hash SHA256 do fingerprint
    user_agent = models.CharField(max_length=255, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'user_devices'
        indexes = [
            models.Index(fields=['user'], name='idx_userdevice_user'),
            models.Index(fields=['device_id'], name='idx_userdevice_device_id'),
        ]