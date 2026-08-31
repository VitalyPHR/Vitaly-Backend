import datetime
import uuid
from ..base import BaseSharingTestCase
from django.contrib.auth import get_user_model
from apps.sharing.models import AccessAuditLog, AuditAction
from apps.users.models import Profile, ProfileTypes, GenderBiologic


User = get_user_model()


class AccessAuditLogTestCase(BaseSharingTestCase):
    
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
        temp_user.hard_delete()
        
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
        temp_profile.hard_delete()

        # O histórico de auditoria do sistema precisa ser imutável e persistir
        log.refresh_from_db()
        self.assertIsNone(log.profile)
        self.assertEqual(log.action, AuditAction.COMPARTILHAMENTO)