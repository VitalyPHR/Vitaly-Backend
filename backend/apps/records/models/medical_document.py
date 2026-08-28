import uuid
from django.db import models
from django.conf import settings
from common.models import SoftDeleteModel


class DocumentTypes(models.TextChoices):
    RECEITA_MEDICA = 'RECEITA_MEDICA', 'Receita Médica'
    EXAME_LABORATORIAL = 'EXAME_LABORATORIAL', 'Exame Laboratorial'
    CARTEIRA_VACINACAO = 'CARTEIRA_VACINACAO', 'Carteira de Vacinação'
    OUTRO = 'OUTRO', 'Outro'
    

class ProcessedStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pendente'
    PROCESSING = 'PROCESSING', 'Processando'
    DONE = 'DONE', 'Concluído'
    FAILED = 'FAILED', 'Falhou'


class MedicalDocument(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='medical_documents')
    uploaded_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column='uploaded_by_user_id', related_name='uploaded_documents')
    
    document_type = models.CharField(max_length=50, choices=DocumentTypes.choices)
    title = models.CharField(max_length=255)
    
    # Campo oficial integrado ao MinIO/S3
    file = models.FileField(upload_to='medical_docs/%Y/%m/', null=True, blank=True)  # Armazena o caminho do arquivo no MinIO/S3
    
    content_hash = models.BinaryField(unique=False) # BYTEA no Postgres
    document_date = models.DateField(null=True, blank=True)
    issuing_doctor_name = models.CharField(max_length=255, null=True, blank=True)
    issuing_institution = models.CharField(max_length=255, null=True, blank=True)
    is_processed_by_ai = models.BooleanField(default=False)
    processed_status = models.CharField(max_length=50, choices=ProcessedStatus.choices, default=ProcessedStatus.PENDING)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    

    @property
    def storage_url(self):
        """Retorna a URL temporária assinada gerada pelo MinIO/S3"""
        if self.file:
            return self.file.url
        return None

    class Meta:
        db_table = 'medical_documents'
        constraints = [
            models.UniqueConstraint(
                fields=['content_hash'],
                condition=models.Q(deleted_at__isnull=True),
                name='idx_medical_docs_hash_unique_active'
            )
        ]
        indexes = [
            models.Index(fields=['profile'], name='idx_medical_docs_profile', condition=models.Q(deleted_at__isnull=True)),
            models.Index(fields=['processed_status'], name='idx_medical_docs_pending', condition=models.Q(processed_status='PENDING')),
        ]