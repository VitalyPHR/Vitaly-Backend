from rest_framework import serializers
from apps.records.models.medical_document import MedicalDocument


class MedicalDocumentUploadSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    storage_url = serializers.ReadOnlyField()

    class Meta:
        model = MedicalDocument
        fields = [
            "id",
            "profile",
            "document_type",
            "title",
            "file",
            "storage_url",
            "document_date",
            "issuing_doctor_name",
            "issuing_institution",
            "is_processed_by_ai",
            "processed_status",
            "uploaded_at",
        ]
        read_only_fields = ["id", "uploaded_by_user", "is_processed_by_ai", "processed_status", "uploaded_at"]
