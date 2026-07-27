import datetime
from django.utils import timezone
from apps.sharing.tests.base import BaseSharingTestCase
from apps.sharing.models import SharedLinkScope, AccessAuditLog, AuditAction
from apps.sharing.services.sharing_services import (
    create_shared_link,
    consume_shared_link,
    revoke_shared_link,
)


class SharingServicesTestCase(BaseSharingTestCase):

    def test_create_shared_link_generates_token_and_audit_log(self):
        """Testa a criação do link de compartilhamento e geração automática de auditoria."""
        expires = timezone.now() + datetime.timedelta(days=1)

        link = create_shared_link(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PRONTUARIO_COMPLETO,
            expires_at=expires,
            ip_address="10.0.0.1"
        )

        self.assertIsNotNone(link.access_token)
        self.assertEqual(link.view_count, 0)

        # Checa se gravou a auditoria de compartilhamento
        audit = AccessAuditLog.objects.filter(profile=self.profile, action=AuditAction.COMPARTILHAMENTO).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.ip_address, "10.0.0.1")

    def test_consume_shared_link_increments_views_and_logs(self):
        """Testa o consumo de visualização de um link ativo e incremento atômico de visualizações."""
        expires = timezone.now() + datetime.timedelta(hours=2)
        link = create_shared_link(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            expires_at=expires,
            max_views=2
        )

        # Consome 1ª visualização
        success = consume_shared_link(shared_link=link, ip_address="192.168.1.50")
        self.assertTrue(success)
        link.refresh_from_db()
        self.assertEqual(link.view_count, 1)

        # Consome 2ª visualização (atinge o limite max_views)
        success = consume_shared_link(shared_link=link, ip_address="192.168.1.51")
        self.assertTrue(success)
        link.refresh_from_db()
        self.assertEqual(link.view_count, 2)

        # Tentar 3ª visualização deve falhar (estourou o max_views=2)
        success_extra = consume_shared_link(shared_link=link)
        self.assertFalse(success_extra)

    def test_revoke_shared_link(self):
        """Testa a revogação manual de um link de compartilhamento."""
        expires = timezone.now() + datetime.timedelta(hours=5)
        link = create_shared_link(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            expires_at=expires
        )

        revoked_link = revoke_shared_link(shared_link=link, revoked_by_user=self.user)
        self.assertIsNotNone(revoked_link.revoked_at)

        # Consumo pós-revogação deve retornar False
        self.assertFalse(consume_shared_link(shared_link=revoked_link))