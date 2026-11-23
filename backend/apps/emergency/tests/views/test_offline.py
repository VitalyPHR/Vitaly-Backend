from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.records.models import Allergy

User = get_user_model()


class EmergencyOfflineTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user, profile_type=ProfileTypes.TITULAR,
            full_name='Test User', gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.ep = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='tok_offline_123',
            blood_type='O+',
        )
        self.url = f'/api/public/emergency/{self.ep.public_token}/'

    def test_response_has_cache_headers(self):
        """A resposta pública deve conter headers de cache adequados."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('ETag', response)
        self.assertIn('Cache-Control', response)
        self.assertIn('private', response['Cache-Control'])
        self.assertIn('no-cache', response['Cache-Control'])

    def test_conditional_request_returns_304(self):
        """Requisição com If-None-Match igual ao ETag retorna 304."""
        r1 = self.client.get(self.url)
        etag = r1['ETag']
        self.assertIsNotNone(etag)

        r2 = self.client.get(self.url, HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(r2.status_code, status.HTTP_304_NOT_MODIFIED)
        self.assertEqual(len(r2.content), 0)  # sem body

    def test_cached_public_profile_can_be_read_again(self):
        first = self.client.get(self.url)
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        cached = self.client.get(self.url)

        self.assertEqual(cached.status_code, status.HTTP_200_OK)
        self.assertEqual(cached['ETag'], first['ETag'])
        self.assertEqual(cached.data, first.data)

    def test_etag_changes_when_data_changes(self):
        """Alterar o perfil deve gerar novo ETag."""
        r1 = self.client.get(self.url)
        etag1 = r1['ETag']

        with self.captureOnCommitCallbacks(execute=True):
            allergy = Allergy.objects.create(profile=self.profile, allergen_name='Amendoim')
        r2 = self.client.get(self.url, HTTP_IF_NONE_MATCH=etag1)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.data['allergies_list'], 'Amendoim')
        self.assertNotEqual(etag1, r2['ETag'])
        with self.captureOnCommitCallbacks(execute=True):
            allergy.allergen_name = 'Dipirona'
            allergy.save(update_fields=['allergen_name'])
        edited = self.client.get(self.url, HTTP_IF_NONE_MATCH=r2['ETag'])
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.data['allergies_list'], 'Dipirona')
        with self.captureOnCommitCallbacks(execute=True):
            allergy.delete()
        r3 = self.client.get(self.url, HTTP_IF_NONE_MATCH=edited['ETag'])
        self.assertEqual(r3.status_code, 200)
        self.assertIsNone(r3.data['allergies_list'])

    def test_304_sem_leitura_do_banco(self):
        """
        Simula rede instável: se o cliente já tem o dado,
        o backend não precisa reenviar o body inteiro.
        """
        r1 = self.client.get(self.url)
        self.assertEqual(len(r1.content) > 100, True)

        etag = r1['ETag']
        r2 = self.client.get(self.url, HTTP_IF_NONE_MATCH=etag)

        # 304 não tem body
        self.assertEqual(r2.status_code, status.HTTP_304_NOT_MODIFIED)
        self.assertEqual(r2.content, b'')
