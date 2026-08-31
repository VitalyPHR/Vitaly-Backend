import uuid
from django.db import models
from common.models import SoftDeleteModel


class LabResult(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='lab_results')
    source_document = models.ForeignKey('records.MedicalDocument', on_delete=models.SET_NULL, null=True, blank=True, db_column='source_document_id', related_name='lab_results')
    test_name = models.CharField(max_length=255)
    result_value = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    result_unit = models.CharField(max_length=50, null=True, blank=True)
    reference_range_low = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    reference_range_high = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    collected_at = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'lab_results'
        indexes = [
            models.Index(fields=['profile', 'test_name', 'collected_at'], name='idx_lab_results_profile_test')
        ]