from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.records.models import CaregiverLink, CaregiverPermissionLevel, StatusCaregiver
from apps.users.models import Profile, ProfileTypes, GenderBiologic

User = get_user_model()


class DependentViewsTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner_user = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )
        self.other_user = User.objects.create_user(
            email="other@teste.com",
            password="password123"
        )

        # Perfil TITULAR do owner
        self.titular_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01"
        )

        # URL
        self.dependents_url = reverse('dependent-list-create')

        self.client.force_authenticate(user=self.owner_user)

    def test_create_dependent_success(self):
        """Testa se o owner pode criar um dependente com sucesso."""
        data = {
            "full_name": "Pedro Silva",
            "gender_biologic": "M",
            "date_of_birth": "2020-01-01",
            "profile_type": ProfileTypes.DEPENDENTE_CRIANCA,
        }
        response = self.client.post(self.dependents_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["full_name"], "Pedro Silva")
        self.assertEqual(str(response.data["owner_user"]), str(self.owner_user.id))
        self.assertEqual(response.data["profile_type"], ProfileTypes.DEPENDENTE_CRIANCA)

    def test_create_dependent_unauthorized(self):
        """Testa se usuário não autenticado não pode criar dependente."""
        self.client.force_authenticate(user=None)
        data = {
            "full_name": "Pedro Silva",
            "gender_biologic": "M",
            "date_of_birth": "2020-01-01",
            "profile_type": ProfileTypes.DEPENDENTE_CRIANCA,
        }
        response = self.client.post(self.dependents_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_dependents_success(self):
        """Testa se o owner pode listar seus dependentes."""
        # Cria dois dependentes
        Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )
        Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_IDOSO,
            full_name="Maria Silva",
            cpf="11122233344",
            gender_biologic=GenderBiologic.FEMININO,
            date_of_birth="1950-01-01"
        )

        response = self.client.get(self.dependents_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_dependents_excludes_titular(self):
        """Testa se a listagem de dependentes não inclui perfis TITULAR."""
        # Cria um dependente
        Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )

        response = self.client.get(self.dependents_url)
        self.assertEqual(response.data['count'], 1)
        # O perfil TITULAR não está na lista
        for item in response.data['results']:
            self.assertNotEqual(item["profile_type"], ProfileTypes.TITULAR)

    def test_update_dependent_success(self):
        """Testa se o owner pode atualizar um dependente."""
        dependent = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )

        url = reverse('dependent-detail', kwargs={'pk': str(dependent.id)})
        data = {"full_name": "Pedro Silva Junior"}
        response = self.client.patch(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        dependent.refresh_from_db()
        self.assertEqual(dependent.full_name, "Pedro Silva Junior")

    def test_delete_dependent_success(self):
        """Testa se o owner pode deletar um dependente."""
        dependent = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )

        url = reverse('dependent-detail', kwargs={'pk': str(dependent.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Profile.objects.filter(id=dependent.id).exists())

    def test_caregiver_can_update_but_cannot_delete_dependent(self):
        dependent = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01",
        )
        CaregiverLink.objects.create(
            caregiver_user=self.other_user,
            dependent_profile=dependent,
            status=StatusCaregiver.ATIVO,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
        )
        self.client.force_authenticate(user=self.other_user)
        url = reverse('dependent-detail', kwargs={'pk': dependent.id})

        response = self.client.patch(url, {"full_name": "Pedro Silva Junior"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        dependent.refresh_from_db()
        self.assertEqual(dependent.full_name, "Pedro Silva Junior")

    def test_update_dependent_not_owner(self):
        """Testa se um usuário que não é owner não pode atualizar um dependente."""
        dependent = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Pedro Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )

        self.client.force_authenticate(user=self.other_user)
        url = reverse('dependent-detail', kwargs={'pk': str(dependent.id)})
        data = {"full_name": "Pedro Silva Junior"}
        response = self.client.patch(url, data, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


    def test_update_nonexistent_dependent(self):
        """Testa se tentar atualizar um perfil inexistente retorna 404."""
        self.client.force_authenticate(user=self.owner_user)
        url = reverse('dependent-detail', kwargs={'pk': '00000000-0000-0000-0000-000000000000'})
        data = {"full_name": "Inexistente"}
        response = self.client.patch(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
