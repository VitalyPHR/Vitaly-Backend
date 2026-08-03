import uuid
from django.db import models
from django.conf import settings


class ProfileTypes(models.TextChoices):
    TITULAR = "TITULAR", "Titular"
    DEPENDENTE_CRIANCA = "DEPENDENTE_CRIANCA", "Dependente Criança"
    DEPENDENTE_IDOSO = "DEPENDENTE_IDOSO", "Dependente Idoso"


class ViewModePreferences(models.TextChoices):
    PADRAO = "PADRAO", "Padrão"
    IDOSO = "IDOSO", "Idoso"
    INFANTIL = "INFANTIL", "Infantil"


class GenderBiologic(models.TextChoices):
    MASCULINO = "M", "Masculino"
    FEMININO = "F", "Feminino"


class Profile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="owner_user_id", related_name="owned_profiles"
    )
    linked_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="linked_user_id",
        related_name="linked_profiles",
    )
    profile_type = models.CharField(max_length=50, choices=ProfileTypes.choices)
    full_name = models.CharField(max_length=255)
    cpf = models.CharField(max_length=11, null=True, blank=True)
    gender_biologic = models.CharField(max_length=1, choices=GenderBiologic.choices)
    date_of_birth = models.DateField()
    view_mode_preference = models.CharField(
        max_length=50, choices=ViewModePreferences.choices, default=ViewModePreferences.PADRAO
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "profiles"
        constraints = [
            models.UniqueConstraint(
                fields=["cpf"], name="idx_profiles_cpf_unique", condition=models.Q(cpf__isnull=False)
            ),
            models.UniqueConstraint(
                fields=["linked_user"],
                name="idx_profiles_linked_user_id_unique",
                condition=models.Q(linked_user__isnull=False),
            ),
        ]
