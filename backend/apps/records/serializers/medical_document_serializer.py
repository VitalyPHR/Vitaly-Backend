from rest_framework import serializers
from apps.records.models import MedicalDocument


class MedicalDocumentUploadSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    storage_url = serializers.ReadOnlyField()

    class Meta:
        model = MedicalDocument
        fields = [
            'id', 'profile', 'document_type', 'title', 
            'file', 'storage_url', 'document_date', 
            'issuing_doctor_name', 'issuing_institution',
            'is_processed_by_ai', 'processed_status', 'uploaded_at'
        ]
        read_only_fields = ['id', 'uploaded_by_user', 'is_processed_by_ai', 'processed_status', 'uploaded_at', 'storage_url']
        

class MedicalDocumentListSerializer(serializers.ModelSerializer):
    """
    Serializer para listagem e detalhe de documentos.
    Inclui storage_url (URL assinada) para download.
    """
    storage_url = serializers.ReadOnlyField()
    profile_name = serializers.CharField(source='profile.full_name', read_only=True)
    uploaded_by_name = serializers.CharField(source='uploaded_by_user.email', read_only=True)

    class Meta:
        model = MedicalDocument
        fields = [
            'id',
            'profile',
            'profile_name',
            'uploaded_by_user',
            'uploaded_by_name',
            'document_type',
            'title',
            'storage_url',  # <-- essencial para o frontend
            'document_date',
            'issuing_doctor_name',
            'issuing_institution',
            'is_processed_by_ai',
            'processed_status',
            'uploaded_at',
        ]
        read_only_fields = [
            'id', 'profile', 'uploaded_by_user', 'is_processed_by_ai',
            'processed_status', 'uploaded_at', 'storage_url'
        ]