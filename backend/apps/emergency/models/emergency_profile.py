import uuid
from django.db import models
from common.models import SoftDeleteModel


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

    
class EmergencyProfile(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.OneToOneField('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='emergency_profile')
    public_token = models.CharField(max_length=255, unique=False)
    blood_type = models.CharField(max_length=20, choices=BloodTypes.choices, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_organ_donor = models.BooleanField(default=False)
    continuous_medications = models.TextField(null=True, blank=True)
    surgical_history = models.TextField(null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)
    chronic_conditions_list = models.TextField(null=True, blank=True)
    last_updated_at = models.DateTimeField(auto_now=True)

    @property
    def allergies_list(self):
        from apps.records.selectors.allergy_selectors import get_profile_allergies

        allergies = get_profile_allergies(self.profile).select_related('allergen')
        return ', '.join(allergy.display_name for allergy in allergies) or None

    class Meta:
        db_table = 'emergency_profiles'
        indexes = [
            models.Index(fields=['public_token'], name='idx_emerg_public_token')
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['public_token'],
                condition=models.Q(deleted_at__isnull=True),
                name='idx_emerg_public_token_active'
            )
        ]
