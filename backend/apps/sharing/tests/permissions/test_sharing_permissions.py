import datetime
from unittest.mock import Mock
from django.utils import timezone
from apps.sharing.tests.base import BaseSharingTestCase
from apps.sharing.models import SharedLink, SharedLinkScope
from apps.sharing.permissions import IsSharedLinkOwnerOrCaregiver, AllowSharedLinkAccess


class SharingPermissionsTestCase(BaseSharingTestCase):

    def setUp(self):
        super().setUp()
        self.owner_perm = IsSharedLinkOwnerOrCaregiver()
        self.shared_access_perm = AllowSharedLinkAccess()

        self.valid_link = SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            access_token="token_teste_perm",
            expires_at=timezone.now() + datetime.timedelta(hours=1),
            max_views=5,
        )

    def test_owner_permission_granted(self):
        """O criador/dono do perfil tem permissão de gestão do link."""
        request = Mock()
        request.user = self.user
        self.assertTrue(self.owner_perm.has_object_permission(request, None, self.valid_link))

    def test_shared_link_access_permission_valid_and_invalid(self):
        """Testa validação de regras de acesso do link (validade, limite de views)."""
        request = Mock()

        # Link Válido
        self.assertTrue(self.shared_access_perm.has_object_permission(request, None, self.valid_link))

        # Simula estouro de limite de visualizações
        self.valid_link.view_count = 5
        self.valid_link.save()
        self.assertFalse(self.shared_access_perm.has_object_permission(request, None, self.valid_link))
