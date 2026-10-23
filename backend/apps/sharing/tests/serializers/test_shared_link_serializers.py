from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.sharing.models import SharedLink, SharedLinkScope
from apps.sharing.serializers import (
    SharedLinkCreateSerializer,
    SharedLinkSerializer,
)
from apps.sharing.tests.base import BaseSharingTestCase


class SharedLinkCreateSerializerTest(BaseSharingTestCase):
    def _payload(self, **overrides):
        base = {
            'profile_id': str(self.profile.id),
            'scope': SharedLinkScope.DOCUMENTO_UNICO,
            'expires_at': (timezone.now() + timedelta(days=1)).isoformat(),
            'resource_id': '00000000-0000-0000-0000-000000000001',
        }
        base.update(overrides)
        return base

    # ─── Expiração ─────────────────────────────────────
    def test_valid_payload(self):
        s = SharedLinkCreateSerializer(data=self._payload())
        self.assertTrue(s.is_valid(), s.errors)

    def test_expires_at_in_past_is_rejected(self):
        s = SharedLinkCreateSerializer(data=self._payload(
            expires_at=(timezone.now() - timedelta(hours=1)).isoformat(),
        ))
        self.assertFalse(s.is_valid())
        self.assertIn('expires_at', s.errors)

    def test_expires_at_too_far_ahead_is_rejected(self):
        s = SharedLinkCreateSerializer(data=self._payload(
            expires_at=(timezone.now() + timedelta(days=45)).isoformat(),
        ))
        self.assertFalse(s.is_valid())
        self.assertIn('expires_at', s.errors)

    # ─── resource_id vs scope ──────────────────────────
    def test_documento_unico_requires_resource_id(self):
        s = SharedLinkCreateSerializer(data=self._payload(resource_id=None))
        self.assertFalse(s.is_valid())
        self.assertIn('resource_id', s.errors)

    def test_emergency_scope_must_not_have_resource_id(self):
        s = SharedLinkCreateSerializer(data=self._payload(
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            resource_id='00000000-0000-0000-0000-000000000001',
        ))
        self.assertFalse(s.is_valid())
        self.assertIn('resource_id', s.errors)

    def test_full_record_scope_without_resource_id_is_valid(self):
        s = SharedLinkCreateSerializer(data=self._payload(
            scope=SharedLinkScope.PRONTUARIO_COMPLETO,
            resource_id=None,
        ))
        self.assertTrue(s.is_valid(), s.errors)

    # ─── max_views ─────────────────────────────────────
    def test_max_views_zero_is_rejected(self):
        s = SharedLinkCreateSerializer(data=self._payload(max_views=0))
        self.assertFalse(s.is_valid())
        self.assertIn('max_views', s.errors)

    def test_max_views_null_is_accepted(self):
        s = SharedLinkCreateSerializer(data=self._payload(max_views=None))
        self.assertTrue(s.is_valid(), s.errors)


class SharedLinkSerializerTest(BaseSharingTestCase):
    def setUp(self):
        super().setUp()
        self.link = SharedLink.objects.create(
            profile=self.profile,
            created_by_user=self.user,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_abc_123',
            expires_at=timezone.now() + timedelta(hours=2),
            max_views=5,
        )

    def test_fields_and_share_url(self):
        s = SharedLinkSerializer(self.link)
        data = s.data

        self.assertEqual(data['scope'], SharedLinkScope.PERFIL_EMERGENCIA)
        self.assertEqual(data['access_token'], 'tok_abc_123')
        self.assertTrue(data['share_url'].endswith('/shared/tok_abc_123'))
        self.assertEqual(data['view_count'], 0)
        self.assertIsNone(data['revoked_at'])

    def test_is_active_true_for_fresh_link(self):
        s = SharedLinkSerializer(self.link)
        self.assertTrue(s.data['is_active'])
        self.assertFalse(s.data['is_expired'])
        self.assertFalse(s.data['is_revoked'])
        self.assertFalse(s.data['is_view_limit_reached'])

    def test_is_expired_flag(self):
        self.link.expires_at = timezone.now() - timedelta(minutes=1)
        self.link.save()
        s = SharedLinkSerializer(self.link)
        self.assertTrue(s.data['is_expired'])
        self.assertFalse(s.data['is_active'])

    def test_is_revoked_flag(self):
        self.link.revoked_at = timezone.now()
        self.link.save()
        s = SharedLinkSerializer(self.link)
        self.assertTrue(s.data['is_revoked'])
        self.assertFalse(s.data['is_active'])

    def test_is_view_limit_reached_flag(self):
        self.link.view_count = 5
        self.link.save()
        s = SharedLinkSerializer(self.link)
        self.assertTrue(s.data['is_view_limit_reached'])
        self.assertFalse(s.data['is_active'])

    def test_view_limit_none_never_reached(self):
        self.link.max_views = None
        self.link.view_count = 9999
        self.link.save()
        s = SharedLinkSerializer(self.link)
        self.assertFalse(s.data['is_view_limit_reached'])