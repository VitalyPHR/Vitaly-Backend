import uuid
from django.db import models
from common.models import SoftDeleteModel


class AiAssistantChat(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='ai_assistant_chats')
    session_title = models.CharField(max_length=255, null=True, blank=True)
    chat_history = models.JSONField() # JSONB no PG mapeia para JSONField
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_assistant_chats'