from unittest.mock import Mock
from apps.records.tests.base import BaseRecordsTestCase
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.records.permissions import HasProfileAccess


class RecordPermissionsTestCase(BaseRecordsTestCase):

    def setUp(self):
        super().setUp()
        self.permission = HasProfileAccess()
        self.request = Mock()

    def test_owner_has_full_permission(self):
        """Garante acesso total ao dono do perfil."""
        self.request.user = self.user_owner
        self.request.method = "POST"
        self.assertTrue(self.permission.has_object_permission(self.request, None, self.profile))

    def test_caregiver_read_only_blocks_write_methods(self):
        """Garante que cuidador com permissão VISUALIZACAO seja bloqueado ao tentar POST/PUT."""
        CaregiverLink.objects.create(
            caregiver_user=self.user_caregiver,
            dependent_profile=self.profile,
            status=StatusCaregiver.ATIVO,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO
        )

        self.request.user = self.user_caregiver
        
        # Leitura é permitida
        self.request.method = "GET"
        self.assertTrue(self.permission.has_object_permission(self.request, None, self.profile))

        # Escrita é negada
        self.request.method = "POST"
        self.assertFalse(self.permission.has_object_permission(self.request, None, self.profile))