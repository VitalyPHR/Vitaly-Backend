import datetime
import uuid
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.utils import timezone

# Importações do ecossistema Vitaly
from apps.records.models import Profile, ProfileTypes, GenderBiologic
from apps.sharing.models import (
    SharedLink, SharedLinkScope,
    AccessAuditLog, AuditAction
)

User = get_user_model()

class SharingModelsTestCase(TestCase):

    def setUp(self):
        """Configura a infraestrutura de dados para os testes de compartilhamento."""
        # Criação do Usuário Dono e do Perfil associado
        self.user = User.objects.create_user(email="dono.link@vitaly.com", password="password123")
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name="Roberto Marinho",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(1975, 6, 20)
        )

    ## --- Testes de SharedLink ---

    def test_shared_link_creation_and_defaults(self):
        """Testa se o link de compartilhamento é gerado com os valores corretos e defaults."""
        expiration_time = timezone.now() + datetime.timedelta(hours=24)
        resource_uuid = uuid.uuid4()

        link = SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            resource_id=resource_uuid,
            access_token="hash_token_secreto_sha256",
            expires_at=expiration_time,
            max_views=5
        )

        self.assertIsNotNone(link.id)
        self.assertEqual(link.view_count, 0)  # Garante o default de visualizações
        self.assertEqual(link.scope, SharedLinkScope.DOCUMENTO_UNICO)
        self.assertEqual(link.resource_id, resource_uuid)
        self.assertIsNone(link.revoked_at)

    def test_shared_link_token_uniqueness(self):
        """Testa se o banco bloqueia tokens de acesso idênticos (Unique Constraint)."""
        expiration_time = timezone.now() + datetime.timedelta(hours=1)
        
        # Cria o primeiro link com o token X
        SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token="token_unico_gerado",
            expires_at=expiration_time
        )

        # Tentar criar outro link usando EXATAMENTE o mesmo token deve estourar erro de integridade
        with self.assertRaises(IntegrityError):
            SharedLink.objects.create(
                profile=self.profile,
                created_by_user=self.user,
                scope=SharedLinkScope.PRONTUARIO_COMPLETO,
                access_token="token_unico_gerado",
                expires_at=expiration_time
            )

    ## --- Testes de AccessAuditLog ---

    def test_access_audit_log_creation(self):
        """Testa o registro correto de uma ação na auditoria."""
        resource_uuid = uuid.uuid4()
        
        log = AccessAuditLog.objects.create(
            acting_user=self.user,
            profile=self.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type="MedicalDocument",
            resource_id=resource_uuid,
            ip_address="192.168.0.1"
        )

        self.assertIsNotNone(log.id)
        self.assertEqual(log.action, AuditAction.VISUALIZACAO)
        self.assertEqual(log.ip_address, "192.168.0.1")
        self.assertIsNotNone(log.created_at)

    def test_audit_log_persistence_on_user_deletion(self):
        """Garante que a auditoria NUNCA seja apagada se o usuário executor for excluído (SET_NULL)."""
        temp_user = User.objects.create_user(email="auditado@vitaly.com", password="password123")
        
        log = AccessAuditLog.objects.create(
            acting_user=temp_user,
            profile=self.profile,
            action=AuditAction.EXCLUSAO,
            resource_type="Allergy"
        )

        # Deletar o usuário temporário
        temp_user.delete()
        
        # O log precisa continuar existindo no banco de dados, com a chave nula
        log.refresh_from_db()
        self.assertIsNone(log.acting_user)
        self.assertEqual(log.action, AuditAction.EXCLUSAO)

    def test_audit_log_persistence_on_profile_deletion(self):
        """Garante que a auditoria NUNCA seja apagada se o perfil alvo for excluído (SET_NULL)."""
        temp_profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Perfil Temporario",
            gender_biologic=GenderBiologic.FEMININO,
            date_of_birth=datetime.date(2022, 10, 10)
        )

        log = AccessAuditLog.objects.create(
            acting_user=self.user,
            profile=temp_profile,
            action=AuditAction.COMPARTILHAMENTO,
            resource_type="Treatment"
        )

        # Deletar o perfil
        temp_profile.delete()

        # O histórico de auditoria do sistema precisa ser imutável e persistir
        log.refresh_from_db()
        self.assertIsNone(log.profile)
        self.assertEqual(log.action, AuditAction.COMPARTILHAMENTO)