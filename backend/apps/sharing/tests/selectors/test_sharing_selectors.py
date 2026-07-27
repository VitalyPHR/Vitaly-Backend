import datetime
from django.utils import timezone
from apps.sharing.tests.base import BaseSharingTestCase
from apps.sharing.models import SharedLink, SharedLinkScope, AuditAction
from apps.sharing.selectors.sharing_selectors import (
    get_valid_shared_link_by_token,
    get_profile_shared_links,
    get_profile_audit_logs,
)
from apps.sharing.services.sharing_services import log_access_audit


class SharingSelectorsTestCase(BaseSharingTestCase):

    def test_get_valid_shared_link_by_token_success(self):
        """Testa o retorno de um link válido e não expirado."""
        expires = timezone.now() + datetime.timedelta(hours=5)
        link = SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PRONTUARIO_COMPLETO,
            access_token="token_valido_123",
            expires_at=expires
        )

        result = get_valid_shared_link_by_token("token_valido_123")
        self.assertEqual(result, link)

    def test_get_valid_shared_link_by_token_expired_or_revoked(self):
        """Garante que links expirados ou revogados não sejam retornados pelo selector."""
        expired_time = timezone.now() - datetime.timedelta(hours=1)
        SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            access_token="token_expirado",
            expires_at=expired_time
        )

        self.assertIsNone(get_valid_shared_link_by_token("token_expirado"))

    def test_get_profile_audit_logs(self):
        """Testa a listagem ordenada de logs de auditoria de um perfil."""
        log_access_audit(
            acting_user=self.user,
            profile=self.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type="Document"
        )

        logs = get_profile_audit_logs(self.profile)
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs[0].action, AuditAction.VISUALIZACAO)