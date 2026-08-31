import uuid
from django.db import models
from common.models import SoftDeleteModel


class AllergySeverity(models.TextChoices):
    LEVE = 'LEVE', 'Leve'
    MODERADA = 'MODERADA', 'Moderada'
    GRAVE = 'GRAVE', 'Grave'
    

class Allergy(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='allergies')
    allergen_name = models.CharField(max_length=255)
    severity = models.CharField(max_length=50, choices=AllergySeverity.choices, null=True, blank=True)
    reaction_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'allergies'