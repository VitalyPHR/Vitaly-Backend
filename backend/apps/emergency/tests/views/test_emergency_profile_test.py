from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import EmergencyProfile, EmergencyContact

User = get_user_model()


class EmergencyProfileTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse('emergency-profile', kwargs={'profile_id': str(self.profile.id)})

    def test_get_creates_profile_if_not_exists(self):
        """Testa que o GET cria um perfil crítico vazio se não existir."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(EmergencyProfile.objects.filter(profile=self.profile).count(), 1)
        self.assertIsNotNone(response.data['public_token'])

    def test_update_profile_success(self):
        """Testa atualização do perfil crítico."""
        data = {
            'blood_type': 'O+',
            'allergies_list': 'Dipirona, Amendoim',
            'chronic_conditions_list': 'Hipertensão',
        }
        response = self.client.patch(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['blood_type'], 'O+')
        self.assertIsNone(response.data['allergies_list'])

    def test_create_contact(self):
        """Testa criação de contato de emergência."""
        url = reverse('emergency-contact-list-create', kwargs={'profile_id': str(self.profile.id)})
        data = {
            'contact_name': 'Maria Silva',
            'phone_number': '+5511999998888',
            'relationship': 'Mãe',
            'priority_order': 1,
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(EmergencyContact.objects.count(), 1)

    def test_list_contacts(self):
        """Testa listagem de contatos."""
        EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria Silva',
            phone_number='+5511999998888',
            priority_order=1,
        )
        url = reverse('emergency-contact-list-create', kwargs={'profile_id': str(self.profile.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_unauthorized_access(self):
        """Testa que outro usuário não acessa perfil crítico de outro."""
        other_user = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
