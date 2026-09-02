import uuid
from django.db import models


class InteractionSeverity(models.TextChoices):
    LEVE = 'LEVE', 'Leve'
    MODERADA = 'MODERADA', 'Moderada'
    GRAVE = 'GRAVE', 'Grave'

class MedicationInteraction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    medication_a = models.ForeignKey('MedicationsCatalog', on_delete=models.CASCADE, db_column='medication_a_id', related_name='interactions_as_a')
    medication_b = models.ForeignKey('MedicationsCatalog', on_delete=models.CASCADE, db_column='medication_b_id', related_name='interactions_as_b')
    severity = models.CharField(max_length=50, choices=InteractionSeverity.choices)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'medication_interactions'
        unique_together = ('medication_a', 'medication_b')
        constraints = [
            models.CheckConstraint(check=~models.Q(medication_a=models.F('medication_b')), name='check_medication_not_equal')
        ]
    
    
    def __str__(self):
        return f"{self.medication_a} ↔ {self.medication_b}"