import datetime
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from .models.profile import Profile, ProfileTypes, GenderBiologic, ViewModePreferences
from .models.caregiver import CaregiverLink, CaregiverPermissionLevel, StatusCaregiver
from .models.medical_document import MedicalDocument, DocumentTypes, ProcessedStatus
from .models.lab_result import LabResult
from .models.vaccination import VaccinationRecord
from .models.allergy import Allergy, AllergySeverity

# Captura o modelo de usuário customizado definido no settings.AUTH_USER_MODEL
User = get_user_model()

class RecordsModelsTestCase(TestCase):

    def setUp(self):
        """Configura os dados iniciais para os testes."""
        # Criando usuários que serão donos, vinculados ou cuidadores
        self.user_owner = User.objects.create_user(email="owner@teste.com", password="password123")
        self.user_linked = User.objects.create_user(email="linked@teste.com", password="password123")
        self.user_caregiver = User.objects.create_user(email="caregiver@teste.com", password="password123")
        
        # Criando um perfil base para ser usado nos testes de histórico médico
        self.profile = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(1990, 1, 1)
        )

    ## --- Testes do Modelo Profile ---

    def test_profile_creation(self):
        """Testa se o perfil é criado com sucesso e respeita os valores default."""
        self.assertEqual(self.profile.view_mode_preference, ViewModePreferences.PADRAO)
        self.assertEqual(self.profile.full_name, "João Silva")
        self.assertIsNotNone(self.profile.id)
        

    def test_profile_cpf_unique_constraint(self):
        """Testa se a restrição de CPF impede duplicatas."""
        with self.assertRaises(IntegrityError):
            Profile.objects.create(
                owner_user=self.user_owner,
                profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
                full_name="João Filho",
                cpf="12345678901",  # CPF Duplicado (já criado no setUp)
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(2015, 5, 5)
            )
            

    def test_profile_multiple_null_cpfs_allowed(self):
        """Testa se a UniqueConstraint condicional permite múltiplos CPFs nulos."""
        profile_null_1 = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Criança Sem CPF 1",
            cpf=None,
            gender_biologic=GenderBiologic.FEMININO,
            date_of_birth=datetime.date(2018, 1, 1)
        )
        profile_null_2 = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Criança Sem CPF 2",
            cpf=None,
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(2020, 2, 2)
        )
        self.assertIsNotNone(profile_null_1.id)
        self.assertIsNotNone(profile_null_2.id)


    def test_profile_linked_user_unique_constraint(self):
        """Testa se o linked_user é único apenas quando não for nulo."""
        # Vincula o user_linked ao perfil principal do setup
        self.profile.linked_user = self.user_linked
        self.profile.save()

        # Tentar vincular o MESMO usuário a outro perfil deve falhar
        with self.assertRaises(IntegrityError):
            Profile.objects.create(
                owner_user=self.user_owner,
                linked_user=self.user_linked,  # Usuário já vinculado em outro lugar
                profile_type=ProfileTypes.DEPENDENTE_IDOSO,
                full_name="Vovô Silva",
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(1950, 1, 1)
            )

    ## --- Testes do Modelo CaregiverLink ---

    def test_caregiver_link_creation_and_uniqueness(self):
        """Testa a criação do vínculo de cuidador e a regra de unique_together."""
        link = CaregiverLink.objects.create(
            caregiver_user=self.user_caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO
        )
        self.assertEqual(link.status, StatusCaregiver.PENDENTE)

        # Tentar duplicar exatamente a mesma relação de cuidador + dependente deve falhar
        with self.assertRaises(IntegrityError):
            CaregiverLink.objects.create(
                caregiver_user=self.user_caregiver,
                dependent_profile=self.profile,
                permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA
            )

    ## --- Testes de Documentos Médicos e Histórico ---

    def test_medical_document_creation_and_hash_uniqueness(self):
        """Testa a inserção de documentos de saúde e a unicidade do content_hash (BinaryField)."""
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.user_owner,
            document_type=DocumentTypes.RECEITA_MEDICA,
            title="Receita Controlada",
            storage_url="https://storage.googleapis.com/bucket/receita1.pdf",
            content_hash=b"hash_binario_unico_123"  # Passando o hash como bytes
        )
        self.assertEqual(doc.processed_status, ProcessedStatus.PENDING)

        # Tentar salvar outro documento com o exato mesmo hash binário deve quebrar a unicidade
        with self.assertRaises(IntegrityError):
            MedicalDocument.objects.create(
                profile=self.profile,
                uploaded_by_user=self.user_owner,
                document_type=DocumentTypes.EXAME_LABORATORIAL,
                title="Exame de Sangue",
                storage_url="https://storage.googleapis.com/bucket/exame2.pdf",
                content_hash=b"hash_binario_unico_123"  # Hash duplicado
            )
            

    def test_lab_result_creation(self):
        """Testa o salvamento de resultados numéricos com DecimalField."""
        result = LabResult.objects.create(
            profile=self.profile,
            test_name="Glicose em Jejum",
            result_value=95.50,
            result_unit="mg/dL",
            reference_range_high=99.00,
            collected_at=datetime.date.today()
        )
        # Convertendo para float apenas para asserção simples
        self.assertEqual(float(result.result_value), 95.50)
        
    
    
    def test_vaccination_record_creation(self):
        """Testa se o registro de vacina é salvo corretamente."""
        vaccine = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name="Pfizer Bivalente",
            dose_label="Reforço",
            batch_number="FX1234",
            administered_at=datetime.date.today()
        )
        self.assertIsNotNone(vaccine.id)
        
        

    def test_allergy_creation(self):
        """Testa o fluxo de criação do registro de alergias."""
        allergy = Allergy.objects.create(
            profile=self.profile,
            allergen_name="Penicilina",
            severity=AllergySeverity.GRAVE,
            reaction_notes="Provoca choque anafilático."
        )
        self.assertEqual(allergy.severity, AllergySeverity.GRAVE)