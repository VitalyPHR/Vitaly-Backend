import uuid
from django.conf import settings
from django.db import models


class AiConsent(models.Model):
    """Consentimento explícito do usuário para IA em um perfil específico."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    profile = models.ForeignKey('users.Profile', on_delete=models.CASCADE)
    terms_version = models.CharField(max_length=50)
    granted_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'profile'], name='unique_ai_consent_user_profile')]
