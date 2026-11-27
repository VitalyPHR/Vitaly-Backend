import uuid
import unicodedata
from django.db import models
from common.models import SoftDeleteModel
from apps.treatments.models.medications_catalog import normalize_principle


class Allergen(models.Model):
    class Kind(models.TextChoices):
        SUBSTANCE = 'SUBSTANCE', 'Substância'
        CLASS = 'CLASS', 'Classe'

    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=9, choices=Kind.choices)
    search_key = models.CharField(max_length=255, db_index=True, editable=False)
    umls_cui = models.CharField(max_length=32, blank=True, default='')

    class Meta:
        unique_together = ('kind', 'search_key')

    def save(self, *args, **kwargs):
        self.search_key = normalize_principle(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class AllergenMembership(models.Model):
    group = models.ForeignKey(Allergen, related_name='memberships', on_delete=models.CASCADE,
                              limit_choices_to={'kind': Allergen.Kind.CLASS})
    substance = models.ForeignKey(Allergen, related_name='groups', on_delete=models.CASCADE,
                                  limit_choices_to={'kind': Allergen.Kind.SUBSTANCE})
    source = models.CharField(max_length=255)

    class Meta:
        unique_together = ('group', 'substance')


class MedicationIngredient(models.Model):
    medication = models.ForeignKey('treatments.MedicationsCatalog', related_name='ingredient_links', on_delete=models.CASCADE)
    substance = models.ForeignKey(Allergen, on_delete=models.PROTECT, limit_choices_to={'kind': Allergen.Kind.SUBSTANCE})
    source = models.CharField(max_length=255)

    class Meta:
        unique_together = ('medication', 'substance')


class AllergySeverity(models.TextChoices):
    LEVE = 'LEVE', 'Leve'
    MODERADA = 'MODERADA', 'Moderada'
    GRAVE = 'GRAVE', 'Grave'
    

class Allergy(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='allergies')
    allergen_name = models.CharField(max_length=255)
    allergen = models.ForeignKey(Allergen, null=True, blank=True, on_delete=models.PROTECT)
    severity = models.CharField(max_length=50, choices=AllergySeverity.choices, null=True, blank=True)
    reaction_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'allergies'
        constraints = [models.UniqueConstraint(fields=['profile', 'allergen'],
                       condition=models.Q(deleted_at__isnull=True, allergen__isnull=False),
                       name='unique_active_profile_allergen')]

    @property
    def display_name(self):
        return self.allergen.name if self.allergen_id else unicodedata.normalize('NFC', ' '.join(self.allergen_name.split()))
