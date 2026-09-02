import uuid
from django.db import models


class MedicationsCatalog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commercial_name = models.CharField(max_length=255)
    active_principle = models.CharField(max_length=255)
    package_insert_text = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'medications_catalog'
        verbose_name = 'Medicamento'
        verbose_name_plural = 'Catálogo de Medicamentos'
    
    
    def __str__(self):
        return self.commercial_name