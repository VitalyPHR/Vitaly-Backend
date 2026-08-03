import uuid
from django.db import models
from django.conf import settings


class SharedLinkScope(models.TextChoices):
    PERFIL_EMERGENCIA = "PERFIL_EMERGENCIA", "Perfil de Emergência"
    DOCUMENTO_UNICO = "DOCUMENTO_UNICO", "Documento Único"
    PRONTUARIO_COMPLETO = "PRONTUARIO_COMPLETO", "Prontuário Completo"


class SharedLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        "records.Profile", on_delete=models.CASCADE, db_column="profile_id", related_name="shared_links"
    )
    created_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        db_column="created_by_user_id",
        related_name="created_shared_links",
    )
    scope = models.CharField(max_length=50, choices=SharedLinkScope.choices)
    resource_id = models.UUIDField(null=True, blank=True)
    access_token = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
    max_views = models.IntegerField(null=True, blank=True)
    view_count = models.IntegerField(default=0)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "shared_links"
