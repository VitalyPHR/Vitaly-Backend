from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from django.utils import timezone

User = get_user_model()


class MissingProfileSetupTests(TestCase):
    def test_profile_creation_rejects_invalid_or_duplicate_cpf(self):
        user = User.objects.create_user(email='cpf-setup@example.com', password='synthetic-password')
        client = APIClient()
        client.force_authenticate(user=user)
        payload = {
            'profile_type': ProfileTypes.TITULAR,
            'full_name': 'Pessoa Ficticia',
            'gender_biologic': GenderBiologic.FEMININO,
            'date_of_birth': '1995-04-12',
            'cpf': '11111111111',
        }
        response = client.post(reverse('profile-create'), payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Profile.objects.filter(owner_user=user).exists())
        payload['cpf'] = '12345678909'
        response = client.post(reverse('profile-create'), payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        other = User.objects.create_user(email='cpf-other@example.com', password='synthetic-password')
        client.force_authenticate(user=other)
        response = client.post(reverse('profile-create'), payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('cpf', response.data)

    def test_authenticated_account_can_complete_missing_profile(self):
        user = User.objects.create_user(email='setup@example.com', password='synthetic-password')
        client = APIClient()
        client.force_authenticate(user=user)
        self.assertIsNone(client.get(reverse('rest_user_details')).data['profile'])
        self.assertEqual(client.get(reverse('profile-me')).status_code, status.HTTP_404_NOT_FOUND)

        response = client.post(reverse('profile-create'), {
            'profile_type': ProfileTypes.TITULAR,
            'full_name': 'Pessoa Ficticia',
            'gender_biologic': GenderBiologic.FEMININO,
            'date_of_birth': '1995-04-12',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        profile = Profile.objects.get(owner_user=user, profile_type=ProfileTypes.TITULAR)
        self.assertEqual(client.get(reverse('profile-me')).status_code, status.HTTP_200_OK)
        self.assertEqual(str(client.get(reverse('rest_user_details')).data['profile']['id']), str(profile.pk))


class ProfileViewsTest(TestCase):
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
        
        # Perfil titular do owner
        self.titular_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01",
            view_mode_preference="PADRAO"
        )
        
        # Perfil dependente
        self.dependent_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01",
            view_mode_preference="PADRAO"
        )
        
        # URLs
        self.profile_me_url = reverse('profile-me')
        self.profile_detail_url = reverse('profile-detail', kwargs={'id': str(self.titular_profile.id)})
        self.dependent_detail_url = reverse('profile-detail', kwargs={'id': str(self.dependent_profile.id)})
        self.link_user_url = reverse('profile-link-user', kwargs={'id': str(self.dependent_profile.id)})
        self.profile_delete_url = reverse('profile-delete')
        
        self.client.force_authenticate(user=self.owner_user)
    
    # ============================================================
    # 1.1 GET /api/profiles/me/
    # ============================================================
    def test_get_own_profile_success(self):
        """Testa se o usuário pode obter seu próprio perfil titular."""
        response = self.client.get(self.profile_me_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'João Silva')
        self.assertEqual(response.data['profile_type'], ProfileTypes.TITULAR)
    
    def test_get_profile_me_unauthorized(self):
        """Testa se usuário não autenticado não pode obter perfil."""
        self.client.force_authenticate(user=None)
        response = self.client.get(self.profile_me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    # ============================================================
    # 1.2 PATCH /api/profiles/me/
    # ============================================================
    def test_update_own_profile_success(self):
        """Testa se o usuário pode atualizar seu próprio perfil."""
        data = {
            "full_name": "João Silva Junior",
            "view_mode_preference": "IDOSO"
        }
        response = self.client.patch(self.profile_me_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'João Silva Junior')
        self.assertEqual(response.data['view_mode_preference'], 'IDOSO')
    
    # ============================================================
    # 1.3 GET /api/profiles/{id}/
    # ============================================================
    def test_get_profile_as_owner(self):
        """Testa se o owner pode visualizar o perfil de um dependente."""
        response = self.client.get(self.dependent_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'Pedro Silva')
    

    def test_get_profile_as_caregiver_complete(self):
        """Testa se um cuidador com GESTAO_COMPLETA pode visualizar."""
        # Cria vínculo cuidador
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="token-abc",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )
        
        self.client.force_authenticate(user=self.caregiver_user)
        response = self.client.get(self.dependent_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'Pedro Silva')

    
    def test_get_profile_as_unauthorized(self):
        """Testa se um usuário sem permissão não pode visualizar."""
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.dependent_detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    

    # ============================================================
    # 1.4 PATCH /api/profiles/{id}/
    # ============================================================
    def test_update_dependent_as_owner(self):
        """Testa se o owner pode atualizar um dependente."""
        data = {"full_name": "Pedro Silva Junior"}
        response = self.client.patch(self.dependent_detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.dependent_profile.refresh_from_db()
        self.assertEqual(self.dependent_profile.full_name, 'Pedro Silva Junior')

    
    def test_update_dependent_as_caregiver_complete(self):
        """Testa se um cuidador com GESTAO_COMPLETA pode atualizar."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="token-abc",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )
        
        self.client.force_authenticate(user=self.caregiver_user)
        data = {"full_name": "Pedro Atualizado"}
        response = self.client.patch(self.dependent_detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.dependent_profile.refresh_from_db()
        self.assertEqual(self.dependent_profile.full_name, 'Pedro Atualizado')

    
    def test_update_dependent_as_caregiver_view_only(self):
        """Testa se um cuidador com VISUALIZACAO não pode editar."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO,
            status=StatusCaregiver.ATIVO,
            invite_token="token-def",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )
        
        self.client.force_authenticate(user=self.caregiver_user)
        data = {"full_name": "Tentativa de Edição"}
        response = self.client.patch(self.dependent_detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    
    # ============================================================
    # 1.5 POST /api/profiles/{id}/link-user/
    # ============================================================
    def test_link_user_to_dependent_success(self):
        """Testa se o owner pode vincular um dependente a um usuário existente."""
        data = {"user_id": str(self.other_user.id)}
        response = self.client.post(self.link_user_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.dependent_profile.refresh_from_db()
        self.assertEqual(self.dependent_profile.linked_user, self.other_user)

    
    def test_link_user_to_titular_fails(self):
        """Testa se não é possível vincular um perfil TITULAR a um usuário."""
        url = reverse('profile-link-user', kwargs={'id': str(self.titular_profile.id)})
        data = {"user_id": str(self.other_user.id)}
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Apenas perfis de dependentes", str(response.data))

    
    def test_link_user_already_linked(self):
        """Testa se não é possível vincular um perfil que já tem linked_user."""
        # Primeiro vincula
        self.dependent_profile.linked_user = self.other_user
        self.dependent_profile.save()
        
        data = {"user_id": str(self.other_user.id)}
        response = self.client.post(self.link_user_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("já está vinculado", str(response.data))

    # TESTE DE DELETE DE PERFIL
    

    def test_delete_own_profile_success(self):
        """Testa se o usuário pode deletar seu próprio perfil titular."""
        response = self.client.delete(self.profile_delete_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.titular_profile.refresh_from_db()
        self.assertIsNotNone(self.titular_profile.deleted_at)


    def test_delete_profile_already_deleted(self):
        """Testa se tentar deletar um perfil já deletado retorna 404."""
        self.titular_profile.delete()  # soft delete
        response = self.client.delete(self.profile_delete_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    
    def test_create_titular_success(self):
        """Testa criação de perfil TITULAR quando não há ativo."""
        # Deleta o perfil existente (se houver)
        Profile.objects.filter(owner_user=self.owner_user, profile_type=ProfileTypes.TITULAR).delete()
        data = {
            "profile_type": ProfileTypes.TITULAR,
            "full_name": "Novo Titular",
            "cpf": "12345678901",
            "gender_biologic": "M",
            "date_of_birth": "1990-01-01"
        }
        response = self.client.post(reverse('profile-create'), data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['full_name'], "Novo Titular")


    def test_create_titular_fails_if_active_exists(self):
        """Testa que não é possível criar um segundo TITULAR ativo."""
        data = {
            "profile_type": ProfileTypes.TITULAR,
            "full_name": "Outro",
            "cpf": "98765432100",
            "gender_biologic": "M", 
            "date_of_birth": "1990-01-01"
        }
        response = self.client.post(reverse('profile-create'), data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("já possui um perfil Titular ativo", str(response.data))
