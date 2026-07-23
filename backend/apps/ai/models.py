import uuid
from django.db import models
from django.conf import settings

class StatusOcrResults(models.TextChoices):
    PENDENTE_REVISAO_HUMANA = 'PENDENTE_REVISAO_HUMANA', 'Pendente Revisão Humana'
    APROVADO = 'APROVADO', 'Aprovado'
    REJEITADO = 'REJEITADO', 'Rejeitado'

class AiOcrResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey('records.MedicalDocument', on_delete=models.CASCADE, db_column='document_id', related_name='ocr_results')
    raw_text_extracted = models.TextField(null=True, blank=True)
    structured_json = models.JSONField(null=True, blank=True) # JSONB no PG mapeia para JSONField
    status = models.CharField(max_length=50, choices=StatusOcrResults.choices, default=StatusOcrResults.PENDENTE_REVISAO_HUMANA)
    reviewed_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, db_column='reviewed_by_user_id', related_name='reviewed_ocr_results')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ai_ocr_results'

class AiAssistantChat(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('records.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='ai_assistant_chats')
    session_title = models.CharField(max_length=255, null=True, blank=True)
    chat_history = models.JSONField() # JSONB no PG mapeia para JSONField
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_assistant_chats'