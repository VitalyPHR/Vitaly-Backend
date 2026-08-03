import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser


class ConsentType(models.TextChoices):
    TERMOS_DE_USO = "TERMOS_DE_USO", "Termos de Uso"
    DADOS_SENSIVEIS_SAUDE = "DADOS_SENSIVEIS_SAUDE", "Dados Sensíveis Saúde"
    COMUNICACAO_MARKETING = "COMUNICACAO_MARKETING", "Comunicação Marketing"


class ConsentRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("User", on_delete=models.CASCADE, db_column="user_id", related_name="consent_records")
    consent_type = models.CharField(max_length=50, choices=ConsentType.choices)
    terms_version = models.CharField(max_length=50)
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)

    class Meta:
        db_table = "consent_records"
