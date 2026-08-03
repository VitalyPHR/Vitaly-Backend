import uuid
from django.db import models
from django.conf import settings
from .profile import Profile


class StatusCaregiver(models.TextChoices):
    PENDENTE = "PENDENTE", "Pendente"
    ATIVO = "ATIVO", "Ativo"
    REVOGADO = "REVOGADO", "Revogado"


class CaregiverPermissionLevel(models.TextChoices):
    VISUALIZACAO = "VISUALIZACAO", "Visualização"
    GESTAO_COMPLETA = "GESTAO_COMPLETA", "Gestão Completa"
    APENAS_EMERGENCIA = "APENAS_EMERGENCIA", "Apenas Emergência"


class CaregiverLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    caregiver_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        db_column="caregiver_user_id",
        related_name="caregiver_links",
    )
    dependent_profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, db_column="dependent_profile_id", related_name="caregiver_links"
    )
    permission_level = models.CharField(
        max_length=50, choices=CaregiverPermissionLevel.choices, default=CaregiverPermissionLevel.VISUALIZACAO
    )
    status = models.CharField(max_length=50, choices=StatusCaregiver.choices, default=StatusCaregiver.PENDENTE)
    invite_token = models.CharField(max_length=255, unique=True, null=True, blank=True)
    invited_email = models.CharField(max_length=255, null=True, blank=True)
    invite_expires_at = models.DateTimeField(null=True, blank=True)
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "caregiver_links"
        unique_together = ("caregiver_user", "dependent_profile")
