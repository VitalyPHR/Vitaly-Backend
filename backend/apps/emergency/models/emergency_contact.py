import uuid
from django.db import models
from common.models import SoftDeleteModel


class EmergencyContact(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='emergency_contacts')
    contact_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=20)
    phone_secondary = models.CharField(max_length=20, null=True, blank=True)
    relationship = models.CharField(max_length=50, null=True, blank=True)
    priority_order = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'emergency_contacts'