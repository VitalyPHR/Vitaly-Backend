# apps/users/tests/test_profile_soft_delete.py

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic

User = get_user_model()


class ProfileSoftDeleteTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )
        self.client.force_authenticate(user=self.user)
        
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01"
        )
        self.detail_url = reverse('profile-detail', kwargs={'id': str(self.profile.id)})

    def test_profile_not_found_after_delete(self):
        """Testa se um perfil deletado não aparece na listagem."""
        self.profile.delete()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_profile_can_be_restored(self):
        """Testa se um perfil pode ser restaurado."""
        self.profile.delete()
        # Restaura
        self.profile.restore()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'João Silva')

    def test_delete_cascades_to_caregiver_links(self):
        """Testa se ao deletar um perfil, os caregiver_links também são deletados."""
        # Cria um caregiver_link
        caregiver_user = User.objects.create_user(
            email="caregiver@teste.com",
            password="password123"
        )
        from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
        link = CaregiverLink.objects.create(
            caregiver_user=caregiver_user,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO,
            status=StatusCaregiver.ATIVO,
            invite_token="token123",
            invited_email="caregiver@teste.com"
        )
        
        # Deleta o perfil
        self.profile.delete()
        
        # O link não deve mais aparecer no manager padrão
        self.assertFalse(CaregiverLink.objects.filter(id=link.id).exists())
        # Mas deve existir no all_objects
        self.assertTrue(CaregiverLink.all_objects.filter(id=link.id).exists())