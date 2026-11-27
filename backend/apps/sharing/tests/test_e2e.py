"""
Testes end-to-end do fluxo de compartilhamento.

Simula o ciclo completo:
    criar link → acessar como terceiro → consumir views → revogar → auditar

Testes end-to-end cobrem a integração entre serializers, views,
services, selectors, permissions e models.
"""

from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User, Profile, ProfileTypes, GenderBiologic
from apps.records.models import (
    Allergy,
    MedicalDocument,
    DocumentTypes,
    CaregiverLink,
    StatusCaregiver,
    CaregiverPermissionLevel,
)
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.sharing.models import (
    SharedLink,
    SharedLinkScope,
    AccessAuditLog,
    AuditAction,
)


class SharedLinkE2ETest(TestCase):
    """
    Fluxo completo de compartilhamento com um terceiro (ex: médico sem conta).
    """

    def setUp(self):
        self.client = APIClient()

        # Dono do perfil
        self.owner = User.objects.create_user(
            email='owner@vitaly.com', password='pass'
        )
        self.profile = Profile.objects.create(
            owner_user=self.owner,
            profile_type=ProfileTypes.TITULAR,
            full_name='João Silva',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )

        # Perfil crítico + contato (para o scope de emergência)
        self.emergency = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='emerg_owner_token',
            blood_type='O+',
            chronic_conditions_list='Hipertensão',
        )
        Allergy.objects.create(profile=self.profile, allergen_name='Dipirona')
        EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria (mãe)',
            phone_number='+5511999999999',
        )

        # Documento único (para o scope de documento)
        self.document = MedicalDocument.objects.create(
            profile=self.profile,
            uploaded_by_user=self.owner,
            document_type=DocumentTypes.EXAME_LABORATORIAL,
            title='Hemograma Completo',
            content_hash=b'e2e_doc_hash',
        )

        # Autentica como dono
        self.client.force_authenticate(user=self.owner)

    # ─────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────
    def _create_link(self, scope=SharedLinkScope.PERFIL_EMERGENCIA, **overrides):
        payload = {
            'profile_id': str(self.profile.id),
            'scope': scope,
            'expires_at': (timezone.now() + timedelta(hours=24)).isoformat(),
        }
        if scope == SharedLinkScope.DOCUMENTO_UNICO:
            payload['resource_id'] = str(self.document.id)
        payload.update(overrides)

        response = self.client.post(
            reverse('shared-link-list-create'), payload, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data

    def _access_publicly(self, token):
        """Sai da sessão autenticada e acessa o link público."""
        self.client.force_authenticate(user=None)
        return self.client.get(f'/api/public/shared/{token}/')

    # ═════════════════════════════════════════════════════════
    # FLUXO 1 — CRIAR → ACESSAR → AUDITAR (EMERGÊNCIA)
    # ═════════════════════════════════════════════════════════
    def test_full_flow_emergency_scope(self):
        """
        Cria link de emergência → acessa como terceiro → verifica
        que a ficha crítica aparece, o view_count subiu e a auditoria
        registrou o acesso.
        """
        # 1. Cria o link
        link_data = self._create_link(scope=SharedLinkScope.PERFIL_EMERGENCIA)
        token = link_data['access_token']
        self.assertIn('share_url', link_data)
        self.assertTrue(link_data['is_active'])

        # 2. Acessa publicamente
        response = self._access_publicly(token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['link']['scope'], 'PERFIL_EMERGENCIA')
        self.assertEqual(response.data['data']['blood_type'], 'O+')
        self.assertEqual(response.data['data']['allergies_list'], 'Dipirona')
        self.assertEqual(len(response.data['data']['contacts']), 1)

        # 3. Verifica view_count incrementado
        link = SharedLink.objects.get(id=link_data['id'])
        self.assertEqual(link.view_count, 1)

        # 4. Verifica auditoria
        log = AccessAuditLog.objects.filter(
            action=AuditAction.VISUALIZACAO,
            resource_type=SharedLinkScope.PERFIL_EMERGENCIA,
            profile=self.profile,
        ).first()
        self.assertIsNotNone(log)
        self.assertIsNone(log.acting_user)  # acesso público → sem usuário

    # ═════════════════════════════════════════════════════════
    # FLUXO 2 — CRIAR → ACESSAR → AUDITAR (DOCUMENTO)
    # ═════════════════════════════════════════════════════════
    def test_full_flow_document_scope(self):
        """Link de documento único retorna URL assinada do MinIO."""
        link_data = self._create_link(scope=SharedLinkScope.DOCUMENTO_UNICO)
        response = self._access_publicly(link_data['access_token'])

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['title'], 'Hemograma Completo')
        self.assertIn('storage_url', response.data['data'])

    # ═════════════════════════════════════════════════════════
    # FLUXO 3 — MAX VIEWS
    # ═════════════════════════════════════════════════════════
    def test_max_views_exhaustion(self):
        """Link com max_views=2 bloqueia na 3ª tentativa com 410 Gone."""
        link_data = self._create_link(max_views=2)
        token = link_data['access_token']

        # 1ª leitura — OK
        self.assertEqual(
            self._access_publicly(token).status_code, status.HTTP_200_OK
        )
        # 2ª leitura — OK
        self.assertEqual(
            self._access_publicly(token).status_code, status.HTTP_200_OK
        )
        # 3ª leitura — bloqueado
        r3 = self._access_publicly(token)
        self.assertEqual(r3.status_code, status.HTTP_410_GONE)
        self.assertIn('limite de visualizações', r3.data['detail'])

        # Confirma que o link continua existindo, só esgotado
        self.assertEqual(
            SharedLink.objects.get(id=link_data['id']).view_count, 2
        )

    # ═════════════════════════════════════════════════════════
    # FLUXO 4 — EXPIRAÇÃO
    # ═════════════════════════════════════════════════════════
    def test_expired_link_returns_410(self):
        """Link expirado retorna 410 sem consumir view_count."""
        link_data = self._create_link()
        token = link_data['access_token']

        # Força expiração
        link = SharedLink.objects.get(id=link_data['id'])
        link.expires_at = timezone.now() - timedelta(hours=1)
        link.save(update_fields=['expires_at'])

        response = self._access_publicly(token)
        self.assertEqual(response.status_code, status.HTTP_410_GONE)
        self.assertIn('expirou', response.data['detail'])

        # Não deve ter consumido view
        link.refresh_from_db()
        self.assertEqual(link.view_count, 0)

    # ═════════════════════════════════════════════════════════
    # FLUXO 5 — REVOGAÇÃO
    # ═════════════════════════════════════════════════════════
    def test_full_flow_with_revocation(self):
        """Cria link → acessa 1x → revoga → próxima tentativa dá 410."""
        link_data = self._create_link()
        token = link_data['access_token']

        # 1ª leitura — OK
        self.assertEqual(
            self._access_publicly(token).status_code, status.HTTP_200_OK
        )

        # Volta a autenticar como dono e revoga
        self.client.force_authenticate(user=self.owner)
        revoke_response = self.client.post(
            reverse('shared-link-revoke', kwargs={'id': link_data['id']})
        )
        self.assertEqual(revoke_response.status_code, status.HTTP_200_OK)
        self.assertTrue(revoke_response.data['is_revoked'])

        # Próxima leitura pública → 410
        r = self._access_publicly(token)
        self.assertEqual(r.status_code, status.HTTP_410_GONE)
        self.assertIn('revogado', r.data['detail'])

        # Auditoria de revogação registrada
        self.assertTrue(
            AccessAuditLog.objects.filter(
                action=AuditAction.EDICAO,
                resource_type='SharedLink',
                resource_id=link_data['id'],
            ).exists()
        )

    # ═════════════════════════════════════════════════════════
    # FLUXO 6 — LISTAGEM DE AUDITORIA
    # ═════════════════════════════════════════════════════════
    def test_audit_logs_listing_after_access(self):
        """Após acesso público, o dono consegue ver o log via /audit-logs/."""
        link_data = self._create_link()
        self._access_publicly(link_data['access_token'])

        # Autentica como dono
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            f'/api/audit-logs/?profile_id={self.profile.id}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Filtra apenas os logs de compartilhamento/visualização
        actions = [item['action'] for item in response.data['results']]
        self.assertIn(AuditAction.COMPARTILHAMENTO, actions)
        self.assertIn(AuditAction.VISUALIZACAO, actions)

    # ═════════════════════════════════════════════════════════
    # FLUXO 7 — SEGURANÇA
    # ═════════════════════════════════════════════════════════
    def test_other_user_cannot_see_links(self):
        """Outro usuário não vê os links do owner."""
        self._create_link()
        other = User.objects.create_user(email='other@vitaly.com', password='pass')
        self.client.force_authenticate(user=other)

        response = self.client.get(
            f'/api/shared-links/?profile_id={self.profile.id}'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_caregiver_with_gestao_can_create_link(self):
        """Cuidador com GESTAO_COMPLETA pode criar links em nome do dependente."""
        caregiver = User.objects.create_user(
            email='caregiver@vitaly.com', password='pass'
        )
        CaregiverLink.objects.create(
            caregiver_user=caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token='e2e_caregiver_token',
            invited_email='caregiver@vitaly.com',
        )

        self.client.force_authenticate(user=caregiver)
        link_data = self._create_link()
        self.assertIsNotNone(link_data['access_token'])

        # Acesso público funciona
        response = self._access_publicly(link_data['access_token'])
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_caregiver_view_only_cannot_create_link(self):
        """Cuidador com VISUALIZACAO não pode criar links."""
        caregiver = User.objects.create_user(
            email='viewer@vitaly.com', password='pass'
        )
        CaregiverLink.objects.create(
            caregiver_user=caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO,
            status=StatusCaregiver.ATIVO,
            invite_token='e2e_view_token',
            invited_email='viewer@vitaly.com',
        )

        self.client.force_authenticate(user=caregiver)
        payload = {
            'profile_id': str(self.profile.id),
            'scope': SharedLinkScope.PERFIL_EMERGENCIA,
            'expires_at': (timezone.now() + timedelta(hours=24)).isoformat(),
        }
        response = self.client.post(
            reverse('shared-link-list-create'), payload, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ═════════════════════════════════════════════════════════
    # FLUXO 8 — RN02 (dados críticos apenas)
    # ═════════════════════════════════════════════════════════
    def test_emergency_scope_only_returns_critical_data(self):
        """RN02: escopo de emergência não expõe documentos/exames."""
        link_data = self._create_link(scope=SharedLinkScope.PERFIL_EMERGENCIA)
        response = self._access_publicly(link_data['access_token'])

        data = response.data['data']

        # ✅ Deve conter dados críticos
        self.assertIn('blood_type', data)
        self.assertIn('allergies_list', data)
        self.assertIn('chronic_conditions_list', data)
        self.assertIn('contacts', data)

        # ❌ Não deve conter IDs nem referências internas
        self.assertNotIn('id', data)
        self.assertNotIn('profile', data)
        self.assertNotIn('public_token', data)
        self.assertNotIn('deleted_at', data)
