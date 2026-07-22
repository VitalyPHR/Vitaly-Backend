import uuid
from django.db import models
from django.conf import settings

class ProfileTypes(models.TextChoices):
    TITULAR = 'TITULAR', 'Titular'
    DEPENDENTE_CRIANCA = 'DEPENDENTE_CRIANCA', 'Dependente Criança'
    DEPENDENTE_IDOSO = 'DEPENDENTE_IDOSO', 'Dependente Idoso'

class ViewModePreferences(models.TextChoices):
    PADRAO = 'PADRAO', 'Padrão'
    IDOSO = 'IDOSO', 'Idoso'
    INFANTIL = 'INFANTIL', 'Infantil'

class GenderBiologic(models.TextChoices):
    MASCULINO = 'M', 'Masculino'
    FEMININO = 'F', 'Feminino'

class Profile(models.Model):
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

    class Meta:
        db_table = 'profiles'
        constraints = [
            models.UniqueConstraint(fields=['cpf'], name='idx_profiles_cpf_unique', condition=models.Q(cpf__isnull=False)),
            models.UniqueConstraint(fields=['linked_user'], name='idx_profiles_linked_user_id_unique', condition=models.Q(linked_user__isnull=False))
        ]

# --- Caregivers ---

class StatusCaregiver(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente'
    ATIVO = 'ATIVO', 'Ativo'
    REVOGADO = 'REVOGADO', 'Revogado'

class CaregiverPermissionLevel(models.TextChoices):
    VISUALIZACAO = 'VISUALIZACAO', 'Visualização'
    GESTAO_COMPLETA = 'GESTAO_COMPLETA', 'Gestão Completa'
    APENAS_EMERGENCIA = 'APENAS_EMERGENCIA', 'Apenas Emergência'

class CaregiverLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    caregiver_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column='caregiver_user_id', related_name='caregiver_links')
    dependent_profile = models.ForeignKey(Profile, on_delete=models.CASCADE, db_column='dependent_profile_id', related_name='caregiver_links')
    permission_level = models.CharField(max_length=50, choices=CaregiverPermissionLevel.choices, default=CaregiverPermissionLevel.VISUALIZACAO)
    status = models.CharField(max_length=50, choices=StatusCaregiver.choices, default=StatusCaregiver.PENDENTE)
    invite_token = models.CharField(max_length=255, unique=True, null=True, blank=True)
    invited_email = models.CharField(max_length=255, null=True, blank=True)
    invite_expires_at = models.DateTimeField(null=True, blank=True)
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'caregiver_links'
        unique_together = ('caregiver_user', 'dependent_profile')

# --- Medical Documents & Health History ---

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

class MedicalDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey('Profile', on_delete=models.CASCADE, db_column='profile_id', related_name='medical_documents')
    uploaded_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column='uploaded_by_user_id', related_name='uploaded_documents')
    
    document_type = models.CharField(max_length=50, choices=DocumentTypes.choices)
    title = models.CharField(max_length=255)
    
    # Campo oficial integrado ao MinIO/S3
    file = models.FileField(upload_to='medical_docs/%Y/%m/', null=True, blank=True)  # Armazena o caminho do arquivo no MinIO/S3
    
    content_hash = models.BinaryField(unique=True) # BYTEA no Postgres
    document_date = models.DateField(null=True, blank=True)
    issuing_doctor_name = models.CharField(max_length=255, null=True, blank=True)
    issuing_institution = models.CharField(max_length=255, null=True, blank=True)
    is_processed_by_ai = models.BooleanField(default=False)
    processed_status = models.CharField(max_length=50, choices=ProcessedStatus.choices, default=ProcessedStatus.PENDING)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    @property
    def storage_url(self):
        """Retorna a URL temporária assinada gerada pelo MinIO/S3"""
        if self.file:
            return self.file.url
        return None

    class Meta:
        db_table = 'medical_documents'
        indexes = [
            models.Index(fields=['profile'], name='idx_medical_docs_profile', condition=models.Q(deleted_at__isnull=True)),
            models.Index(fields=['processed_status'], name='idx_medical_docs_pending', condition=models.Q(processed_status='PENDING')),
        ]

class LabResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, db_column='profile_id', related_name='lab_results')
    source_document = models.ForeignKey(MedicalDocument, on_delete=models.SET_NULL, null=True, blank=True, db_column='source_document_id', related_name='lab_results')
    test_name = models.CharField(max_length=255)
    result_value = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    result_unit = models.CharField(max_length=50, null=True, blank=True)
    reference_range_low = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    reference_range_high = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    collected_at = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'lab_results'
        indexes = [
            models.Index(fields=['profile', 'test_name', 'collected_at'], name='idx_lab_results_profile_test')
        ]

class VaccinationRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, db_column='profile_id', related_name='vaccination_records')
    source_document = models.ForeignKey(MedicalDocument, on_delete=models.SET_NULL, null=True, blank=True, db_column='source_document_id', related_name='vaccination_records')
    vaccine_name = models.CharField(max_length=255)
    dose_label = models.CharField(max_length=50, null=True, blank=True)
    batch_number = models.CharField(max_length=100, null=True, blank=True)
    administered_at = models.DateField()
    next_dose_due_at = models.DateField(null=True, blank=True)
    administered_at_location = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'vaccination_records'

class AllergySeverity(models.TextChoices):
    LEVE = 'LEVE', 'Leve'
    MODERADA = 'MODERADA', 'Moderada'
    GRAVE = 'GRAVE', 'Grave'

class Allergy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, db_column='profile_id', related_name='allergies')
    allergen_name = models.CharField(max_length=255)
    severity = models.CharField(max_length=50, choices=AllergySeverity.choices, null=True, blank=True)
    reaction_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'allergies'