from unittest.mock import Mock
from apps.emergency.tests.base import BaseEmergencyTestCase
from apps.emergency.models import EmergencyContact
from apps.emergency.permissions import IsEmergencyProfileOwnerOrCaregiver, AllowPublicTokenReadAccess


class EmergencyPermissionsTestCase(BaseEmergencyTestCase):

    def setUp(self):
        super().setUp()
        self.owner_perm = IsEmergencyProfileOwnerOrCaregiver()
        self.public_perm = AllowPublicTokenReadAccess()
        self.contact = EmergencyContact.objects.create(
            profile=self.profile_titular, contact_name="Irmão", phone_number="333"
        )
        self.request = Mock()

    def test_owner_has_permission(self):
        """Dono do perfil possui acesso total ao contato de emergência."""
        self.request.user = self.user_titular
        self.assertTrue(self.owner_perm.has_object_permission(self.request, None, self.contact))

    def test_public_token_read_access_allows_get(self):
        """Acesso público via token permite leitura sem autenticação."""
        self.request.method = "GET"
        self.assertTrue(self.public_perm.has_permission(self.request, None))
