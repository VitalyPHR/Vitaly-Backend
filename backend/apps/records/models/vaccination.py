import uuid
from django.db import models


class VaccinationRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        "Profile", on_delete=models.CASCADE, db_column="profile_id", related_name="vaccination_records"
    )
    source_document = models.ForeignKey(
        "MedicalDocument",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="source_document_id",
        related_name="vaccination_records",
    )
    vaccine_name = models.CharField(max_length=255)
    dose_label = models.CharField(max_length=50, null=True, blank=True)
    batch_number = models.CharField(max_length=100, null=True, blank=True)
    administered_at = models.DateField()
    next_dose_due_at = models.DateField(null=True, blank=True)
    administered_at_location = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vaccination_records"
