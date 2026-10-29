from django.test import TestCase

from apps.sharing.models import AccessAuditLog, AuditAction
from apps.sharing.serializers import AccessAuditLogSerializer
from apps.sharing.tests.base import BaseSharingTestCase


class AccessAuditLogSerializerTest(BaseSharingTestCase):

    def test_serializer_output(self):
        log = AccessAuditLog.objects.create(
            acting_user=self.user,
            profile=self.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='MedicalDocument',
            ip_address='192.168.0.1',
        )

        data = AccessAuditLogSerializer(log).data

        self.assertEqual(data['action'], AuditAction.VISUALIZACAO)
        self.assertEqual(data['action_display'], 'Visualização')
        self.assertEqual(data['acting_user_email'], self.user.email)
        self.assertEqual(data['profile_name'], self.profile.full_name)
        self.assertEqual(data['resource_type'], 'MedicalDocument')
        self.assertEqual(data['ip_address'], '192.168.0.1')
        self.assertIn('created_at', data)

    def test_handles_null_user_and_profile(self):
        """Não deve quebrar quando acting_user e profile forem NULL (SET_NULL)."""
        log = AccessAuditLog.objects.create(
            acting_user=None,
            profile=None,
            action=AuditAction.EXCLUSAO,
            resource_type='Allergy',
        )

        data = AccessAuditLogSerializer(log).data
        self.assertIsNone(data['acting_user'])
        self.assertIsNone(data['acting_user_email'])
        self.assertIsNone(data['profile'])
        self.assertIsNone(data['profile_name'])
        self.assertEqual(data['action'], AuditAction.EXCLUSAO)