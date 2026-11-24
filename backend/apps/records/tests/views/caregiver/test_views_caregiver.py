from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from django.utils import timezone
from unittest.mock import patch

User = get_user_model()


class CaregiverViewsTest(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Usuários
        self.owner_user = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )
        self.caregiver_user = User.objects.create_user(
            email="caregiver@teste.com",
            password="password123"
        )
        self.other_user = User.objects.create_user(
            email="other@teste.com",
            password="password123"
        )

        # Perfil dependente
        self.dependent_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Joãozinho Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )

        # Autenticação
        self.client.force_authenticate(user=self.owner_user)

        # URLs
        self.invite_url = reverse('caregiver-invite')
        self.accept_url_template = '/api/caregiver/accept/{token}/'
        self.revoke_url_template = '/api/caregiver/revoke/{id}/'
        self.list_url = reverse('caregiver-list', kwargs={'profile_id': str(self.dependent_profile.id)})
        self.my_dependents_url = reverse('my-dependents')

    # ============================================================
    # INVITE
    # ============================================================
    @patch('apps.records.tasks.send_caregiver_invite_email.delay')
    def test_invite_success(self, mock_send_email):
        """Testa se o owner pode convidar um cuidador com sucesso."""
        data = {
            "dependent_profile_id": str(self.dependent_profile.id),
            "caregiver_email": "caregiver@teste.com",
            "permission_level": CaregiverPermissionLevel.GESTAO_COMPLETA,
        }
        response = self.client.post(self.invite_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["dependent_profile_name"], "Joãozinho Silva")
        self.assertEqual(response.data["status"], StatusCaregiver.PENDENTE)
        self.assertIsNotNone(response.data["invite_token"])
        mock_send_email.assert_called_once()

    def test_invite_unauthorized(self):
        """Testa se usuário não autenticado não pode convidar."""
        self.client.force_authenticate(user=None)
        data = {
            "dependent_profile_id": str(self.dependent_profile.id),
            "caregiver_email": "caregiver@teste.com",
            "permission_level": CaregiverPermissionLevel.GESTAO_COMPLETA,
        }
        response = self.client.post(self.invite_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invite_not_owner(self):
        """Testa se um usuário que não é owner não pode convidar."""
        self.client.force_authenticate(user=self.other_user)
        data = {
            "dependent_profile_id": str(self.dependent_profile.id),
            "caregiver_email": "caregiver@teste.com",
            "permission_level": CaregiverPermissionLevel.GESTAO_COMPLETA,
        }
        response = self.client.post(self.invite_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invite_invalid_permission(self):
        """Testa se um nível de permissão inválido é rejeitado."""
        data = {
            "dependent_profile_id": str(self.dependent_profile.id),
            "caregiver_email": "caregiver@teste.com",
            "permission_level": "PERMISSAO_INVALIDA",
        }
        response = self.client.post(self.invite_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("permission_level", str(response.data))

    # ============================================================
    # ACCEPT
    # ============================================================
    def test_accept_success(self):
        """Testa se um cuidador pode aceitar um convite pendente."""
        # Cria convite
        link = CaregiverLink.objects.create(
            caregiver_user=None,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.PENDENTE,
            invite_token="test-token-456",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.caregiver_user)
        url = self.accept_url_template.format(token=link.invite_token)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        link.refresh_from_db()
        self.assertEqual(link.status, StatusCaregiver.ATIVO)
        self.assertEqual(link.caregiver_user, self.caregiver_user)

    def test_accept_expired(self):
        """Testa se um convite expirado não pode ser aceito."""
        link = CaregiverLink.objects.create(
            caregiver_user=None,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.PENDENTE,
            invite_token="test-token-expired",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() - timezone.timedelta(days=1)
        )

        self.client.force_authenticate(user=self.caregiver_user)
        url = self.accept_url_template.format(token=link.invite_token)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("expirou", str(response.data))

    def test_accept_wrong_user(self):
        """Testa se um usuário diferente do convidado não pode aceitar."""
        link = CaregiverLink.objects.create(
            caregiver_user=None,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.PENDENTE,
            invite_token="test-token-wrong",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.other_user)
        url = self.accept_url_template.format(token=link.invite_token)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("não é para você", str(response.data))

    def test_accept_already_processed(self):
        """Testa se um convite já processado não pode ser aceito novamente."""
        link = CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="test-token-done",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.caregiver_user)
        url = self.accept_url_template.format(token=link.invite_token)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("já foi processado", str(response.data))

    # ============================================================
    # REVOKE
    # ============================================================
    def test_revoke_success(self):
        """Testa se o owner pode revogar o acesso de um cuidador ativo."""
        link = CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="test-token-revoke",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.owner_user)
        url = self.revoke_url_template.format(id=str(link.id))
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        link.refresh_from_db()
        self.assertEqual(link.status, StatusCaregiver.REVOGADO)
        self.assertIsNotNone(link.revoked_at)

    def test_revoke_not_active(self):
        """Testa se um vínculo já revogado não pode ser revogado novamente."""
        link = CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.REVOGADO,
            invite_token="test-token-revoked",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.owner_user)
        url = self.revoke_url_template.format(id=str(link.id))
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("não está ativo", str(response.data))

    def test_revoke_not_owner(self):
        """Testa se um usuário que não é owner não pode revogar."""
        link = CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="test-token-revoke",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.other_user)
        url = self.revoke_url_template.format(id=str(link.id))
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # LIST CAREGIVERS
    # ============================================================
    def test_list_caregivers_success(self):
        """Testa se o owner pode listar os cuidadores de um dependente."""
        # Cria dois cuidadores
        caregiver2 = User.objects.create_user(
            email="caregiver2@teste.com",
            password="password123"
        )
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="token1",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )
        CaregiverLink.objects.create(
            caregiver_user=caregiver2,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO,
            status=StatusCaregiver.ATIVO,
            invite_token="token2",
            invited_email="caregiver2@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.owner_user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_caregivers_not_owner(self):
        """Testa se um usuário que não é owner não pode listar cuidadores."""
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # MY DEPENDENTS
    # ============================================================
    def test_my_dependents_success(self):
        """Testa se um cuidador pode listar seus dependentes."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="token1",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

        self.client.force_authenticate(user=self.caregiver_user)
        response = self.client.get(self.my_dependents_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]["dependent_profile_name"], "Joãozinho Silva")

    def test_my_dependents_empty(self):
        """Testa se um cuidador sem vínculos recebe lista vazia."""
        self.client.force_authenticate(user=self.caregiver_user)
        response = self.client.get(self.my_dependents_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
