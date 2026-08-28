import uuid
from django.db import models
from django.conf import settings
from common.models import SoftDeleteModel

class ProfileTypes(models.TextChoices):
    TITULAR = 'TITULAR', 'Titular'
    DEPENDENTE_CRIANCA = 'DEPENDENTE_CRIANCA', 'Dependente Criança'
    DEPENDENTE_IDOSO = 'DEPENDENTE_IDOSO', 'Dependente Idoso'


class ViewModePreferences(models.TextChoices):
    PADRAO = 'PADRAO', 'Padrão'
    IDOSO = 'IDOSO', 'Idoso'
    ESCURO = 'ESCURO', 'Escuro'
    IDOSO_ESCURO = 'IDOSO_ESCURO', 'Idoso Escuro'


class GenderBiologic(models.TextChoices):
    MASCULINO = 'M', 'Masculino'
    FEMININO = 'F', 'Feminino'


class Profile(SoftDeleteModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column='owner_user_id', related_name='owned_profiles')
    linked_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, db_column='linked_user_id', related_name='linked_profiles')
    profile_type = models.CharField(max_length=50, choices=ProfileTypes.choices)
    full_name = models.CharField(max_length=255)
    cpf = models.CharField(max_length=11, null=True, blank=True)
    gender_biologic = models.CharField(max_length=1, choices=GenderBiologic.choices)
    date_of_birth = models.DateField()
    view_mode_preference = models.CharField(max_length=50, choices=ViewModePreferences.choices, default=ViewModePreferences.PADRAO)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def delete(self, using=None, keep_parents=False):
        # 1. Cuidadores
        for link in self.caregiver_links.all():
            link.delete()

        # 2. Documentos médicos
        for doc in self.medical_documents.all():
            doc.delete()

        # 3. Tratamentos (e eles deletam seus schedules)
        for treatment in self.treatments.all():
            treatment.delete()

        # 4. Alergias
        for allergy in self.allergies.all():
            allergy.delete()

        # 5. Exames
        for lab in self.lab_results.all():
            lab.delete()

        # 6. Vacinas
        for vaccine in self.vaccination_records.all():
            vaccine.delete()

        # 7. Contatos de emergência
        for contact in self.emergency_contacts.all():
            contact.delete()

        # 8. Perfil de emergência (OneToOne)
        if hasattr(self, 'emergency_profile'):
            self.emergency_profile.delete()

        # 9. Histórico de chats IA
        for chat in self.ai_assistant_chats.all():
            chat.delete()

        # 10. Se houver outros, adicione aqui.

        # Finalmente, deleta o próprio perfil (soft)
        super().delete(using=using, keep_parents=keep_parents)


    class Meta:
        db_table = 'profiles'
        constraints = [
            # CPF único apenas para registros ativos (não deletados)
            models.UniqueConstraint(
                fields=['cpf'],
                condition=models.Q(cpf__isnull=False, deleted_at__isnull=True),
                name='idx_profiles_cpf_unique_active'
            ),
            # linked_user único apenas para registros ativos
            models.UniqueConstraint(
                fields=['linked_user'],
                condition=models.Q(linked_user__isnull=False, deleted_at__isnull=True),
                name='idx_profiles_linked_user_id_unique_active'
            ),
        ]