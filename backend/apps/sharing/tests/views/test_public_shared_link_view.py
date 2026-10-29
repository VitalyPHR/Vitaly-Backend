from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User, Profile, ProfileTypes, GenderBiologic
from apps.sharing.models import SharedLink, SharedLinkScope, AccessAuditLog, AuditAction
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.records.models import MedicalDocument, DocumentTypes


class PublicSharedLinkViewTest(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(email='owner@t.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.owner,
            profile_type=ProfileTypes.TITULAR,
            full_name='Titular',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )

        # Perfil crítico + contato (para o scope de emergência)
        self.emergency = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='emerg_token',
            blood_type='O+',
            allergies_list='Dipirona',
            chronic_conditions_list='Hipertensão',
        )
        EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria',
            phone_number='+5511999999999',
        )

        # Sem autenticação
        self.client.force_authenticate(user=None)

    def _make_link(self, **overrides):
        base = {
            'profile': self.profile,
            'created_by_user': self.owner,
            'scope': SharedLinkScope.PERFIL_EMERGENCIA,
            'access_token': 'tok_public_abc',
            'expires_at': timezone.now() + timedelta(hours=1),
        }
        base.update(overrides)
        return SharedLink.objects.create(**base)

    def _url(self, token):
        return f'/api/public/shared/{token}/'

    # ═══════════════════════════════════════════════════════
    # SUCESSO
    # ═══════════════════════════════════════════════════════
    def test_emergency_scope_success(self):
        self._make_link()
        response = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('link', response.data)
        self.assertIn('data', response.data)
        self.assertEqual(response.data['link']['scope'], SharedLinkScope.PERFIL_EMERGENCIA)
        self.assertEqual(response.data['data']['blood_type'], 'O+')
        self.assertEqual(len(response.data['data']['contacts']), 1)

    def test_full_record_scope_success(self):
        self._make_link(
            scope=SharedLinkScope.PRONTUARIO_COMPLETO,
            access_token='tok_full_abc',
        )
        response = self.client.get(self._url('tok_full_abc'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('patient', response.data['data'])
        self.assertEqual(response.data['data']['patient']['full_name'], 'Titular')
        self.assertIn('active_treatments', response.data['data'])

    def test_document_scope_success(self):
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.owner,
            document_type=DocumentTypes.EXAME_LABORATORIAL,
            title='Hemograma',
            content_hash=b'hash_doc_public',
        )
        self._make_link(
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            resource_id=doc.id,
            access_token='tok_doc_abc',
        )
        response = self.client.get(self._url('tok_doc_abc'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['title'], 'Hemograma')

    # ═══════════════════════════════════════════════════════
    # ERROS DE ESTADO
    # ═══════════════════════════════════════════════════════
    def test_expired_link_returns_410(self):
        self._make_link(expires_at=timezone.now() - timedelta(hours=1))
        response = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertIn('expirou', response.data['detail'])

    def test_revoked_link_returns_410(self):
        self._make_link(revoked_at=timezone.now())
        response = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertIn('revogado', response.data['detail'])

    def test_max_views_reached_returns_410(self):
        self._make_link(max_views=2, view_count=2)
        response = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertIn('limite de visualizações', response.data['detail'])

    def test_not_found_token_returns_404(self):
        response = self.client.get(self._url('tok_inexistente'))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_document_deleted_returns_410(self):
        doc = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.owner,
            document_type=DocumentTypes.EXAME_LABORATORIAL,
            title='Temporário',
            content_hash=b'hash_temp',
        )
        self._make_link(
            scope=SharedLinkScope.DOCUMENTO_UNICO,
            resource_id=doc.id,
            access_token='tok_doc_deleted',
        )
        doc.delete()  # soft delete

        response = self.client.get(self._url('tok_doc_deleted'))
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertIn('não está mais disponível', response.data['detail'])

    # ═══════════════════════════════════════════════════════
    # CONSUMO E AUDITORIA
    # ═══════════════════════════════════════════════════════
    def test_view_count_increments(self):
        link = self._make_link(max_views=3)
        self.client.get(self._url('tok_public_abc'))
        link.refresh_from_db()
        self.assertEqual(link.view_count, 1)

        self.client.get(self._url('tok_public_abc'))
        link.refresh_from_db()
        self.assertEqual(link.view_count, 2)

    def test_audit_log_created_on_access(self):
        link = self._make_link()
        self.client.get(self._url('tok_public_abc'))

        log = AccessAuditLog.objects.filter(
        action=AuditAction.VISUALIZACAO,
        resource_type=link.scope,        # ✅ usa o scope real
        profile=self.profile,
    ).first()
        self.assertIsNotNone(log)
        self.assertIsNone(log.acting_user)

    def test_max_views_enforced_after_limit(self):
        self._make_link(max_views=1)

        r1 = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(r1.status_code, status.HTTP_200_OK)

        r2 = self.client.get(self._url('tok_public_abc'))
        self.assertEqual(r2.status_code, status.HTTP_410_GONE)

    # ═══════════════════════════════════════════════════════
    # SEGURANÇA / LGPD
    # ═══════════════════════════════════════════════════════
    def test_emergency_scope_does_not_expose_sensitive_fields(self):
        """RN02: dados críticos apenas, nunca exames/receitas/IDs."""
        self._make_link()
        response = self.client.get(self._url('tok_public_abc'))

        data = response.data['data']
        # Não deve expor
        self.assertNotIn('id', data)
        self.assertNotIn('profile', data)
        self.assertNotIn('public_token', data)
        self.assertNotIn('deleted_at', data)  # esse campo não é do serializer público
        # Deve expor
        self.assertIn('blood_type', data)
        self.assertIn('allergies_list', data)
        self.assertIn('continuous_medications', data) 
        self.assertIn('chronic_conditions_list', data)
        self.assertIn('contacts', data)