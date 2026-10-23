from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User, Profile, ProfileTypes, GenderBiologic
from apps.sharing.models import SharedLink, SharedLinkScope, AccessAuditLog, AuditAction
from apps.records.models import (
    CaregiverLink, StatusCaregiver, CaregiverPermissionLevel,
)


class SharedLinkViewsTest(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Usuários
        self.owner = User.objects.create_user(email='owner@t.com', password='pass')
        self.caregiver = User.objects.create_user(email='caregiver@t.com', password='pass')
        self.other = User.objects.create_user(email='other@t.com', password='pass')

        # Perfil
        self.profile = Profile.objects.create(
            owner_user=self.owner,
            profile_type=ProfileTypes.TITULAR,
            full_name='Titular',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )

        self.client.force_authenticate(user=self.owner)
        self.list_url = reverse('shared-link-list-create')

    def _payload(self, **overrides):
        base = {
            'profile_id': str(self.profile.id),
            'scope': SharedLinkScope.PERFIL_EMERGENCIA,
            'expires_at': (timezone.now() + timedelta(hours=24)).isoformat(),
        }
        base.update(overrides)
        return base

    # ═══════════════════════════════════════════════════════
    # CREATE
    # ═══════════════════════════════════════════════════════
    def test_create_shared_link_success(self):
        response = self.client.post(self.list_url, self._payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('access_token', response.data)
        self.assertIn('share_url', response.data)
        self.assertTrue(response.data['share_url'].endswith(
            f"/shared/{response.data['access_token']}"
        ))
        self.assertEqual(response.data['scope'], SharedLinkScope.PERFIL_EMERGENCIA)
        self.assertTrue(response.data['is_active'])

    def test_create_creates_audit_log(self):
        response = self.client.post(self.list_url, self._payload(), format='json')
        link_id = response.data['id']

        log = AccessAuditLog.objects.filter(
            action=AuditAction.COMPARTILHAMENTO,
            resource_type='SharedLink',
            resource_id=link_id,
        ).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.acting_user, self.owner)

    def test_create_unauthorized_profile(self):
        other_profile = Profile.objects.create(
            owner_user=self.other,
            profile_type=ProfileTypes.TITULAR,
            full_name='Other',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        response = self.client.post(
            self.list_url,
            self._payload(profile_id=str(other_profile.id)),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_unauthenticated(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(self.list_url, self._payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_documento_unico_requires_resource_id(self):
        response = self.client.post(
            self.list_url,
            self._payload(scope=SharedLinkScope.DOCUMENTO_UNICO),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_expired_link_rejected(self):
        response = self.client.post(
            self.list_url,
            self._payload(expires_at=(timezone.now() - timedelta(hours=1)).isoformat()),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ═══════════════════════════════════════════════════════
    # LIST
    # ═══════════════════════════════════════════════════════
    def test_list_returns_active_links(self):
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok1',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok2',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)
        self.assertEqual(response.data['count'], 2)

    def test_list_excludes_expired(self):
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_valid',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_expired',
            expires_at=timezone.now() - timedelta(hours=1),
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['access_token'], 'tok_valid')

    def test_list_with_active_only_false_returns_all(self):
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_valid',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_expired',
            expires_at=timezone.now() - timedelta(hours=1),
        )
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&active_only=false'
        )
        self.assertEqual(len(response.data['results']), 2)

    def test_list_without_profile_id_returns_400(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_unauthorized(self):
        other_profile = Profile.objects.create(
            owner_user=self.other,
            profile_type=ProfileTypes.TITULAR,
            full_name='Other',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        response = self.client.get(
            self.list_url + f'?profile_id={other_profile.id}'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_caregiver_can_list(self):
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token='tok_cg',
            invited_email='caregiver@t.com',
        )
        self.client.force_authenticate(user=self.caregiver)
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # ═══════════════════════════════════════════════════════
    # DETAIL
    # ═══════════════════════════════════════════════════════
    def test_detail_success(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_detail',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        url = reverse('shared-link-detail', kwargs={'id': str(link.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['access_token'], 'tok_detail')

    def test_detail_not_found(self):
        url = reverse('shared-link-detail', kwargs={
            'id': '00000000-0000-0000-0000-000000000000'
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_unauthorized(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_detail',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.client.force_authenticate(user=self.other)
        url = reverse('shared-link-detail', kwargs={'id': str(link.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ═══════════════════════════════════════════════════════
    # REVOKE
    # ═══════════════════════════════════════════════════════
    def test_revoke_success(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_revoke',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        url = reverse('shared-link-revoke', kwargs={'id': str(link.id)})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data['revoked_at'])
        self.assertTrue(response.data['is_revoked'])
        self.assertFalse(response.data['is_active'])

        link.refresh_from_db()
        self.assertIsNotNone(link.revoked_at)

    def test_revoke_creates_audit_log(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_revoke_audit',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        url = reverse('shared-link-revoke', kwargs={'id': str(link.id)})
        self.client.post(url)

        log = AccessAuditLog.objects.filter(
            action=AuditAction.EDICAO,
            resource_type='SharedLink',
            resource_id=link.id,
        ).first()
        self.assertIsNotNone(log)

    def test_revoke_twice_returns_400(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_revoke_twice',
            expires_at=timezone.now() + timedelta(hours=1),
            revoked_at=timezone.now(),
        )
        url = reverse('shared-link-revoke', kwargs={'id': str(link.id)})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_revoke_unauthorized(self):
        link = SharedLink.objects.create(
            profile=self.profile, created_by_user=self.owner,
            scope=SharedLinkScope.PERFIL_EMERGENCIA,
            access_token='tok_revoke_unauth',
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.client.force_authenticate(user=self.other)
        url = reverse('shared-link-revoke', kwargs={'id': str(link.id)})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)