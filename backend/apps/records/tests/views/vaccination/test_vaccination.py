from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import VaccinationRecord
from datetime import date

User = get_user_model()


class VaccinationTest(TestCase):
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
        self.list_url = reverse('vaccination-list-create')

    def test_create_vaccination(self):
        data = {
            'profile': str(self.profile.id),
            'vaccine_name': 'COVID-19',
            'dose_label': '1ª dose',
            'batch_number': 'AB1234',
            'administered_at': '2024-01-01',
            'next_dose_due_at': '2024-02-01',
            'administered_at_location': 'Posto de Saúde Central'
        }
        response = self.client.post(self.list_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VaccinationRecord.objects.count(), 1)

    def test_list_vaccinations(self):
        # Cria uma vacina
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_update_vaccination(self):
        vac = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        url = reverse('vaccination-detail', kwargs={'id': str(vac.id)})
        data = {'vaccine_name': 'COVID-19 (Moderna)'}
        response = self.client.patch(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        vac.refresh_from_db()
        self.assertEqual(vac.vaccine_name, 'COVID-19 (Moderna)')

    def test_delete_vaccination(self):
        vac = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        url = reverse('vaccination-detail', kwargs={'id': str(vac.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(VaccinationRecord.objects.count(), 0)