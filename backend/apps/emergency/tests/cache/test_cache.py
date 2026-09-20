from django.test import TestCase, override_settings
from django.core.cache import cache
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.emergency.cache import key_public_profile, key_token

User = get_user_model()


# Força uso do cache local em memória para testes
@override_settings(CACHES={
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'test-cache',
    }
})
class EmergencyCacheTest(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.ep = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='tok_cache_123',
            blood_type='O+',
            allergies_list='Dipirona',
        )

    def test_public_endpoint_caches_response(self):
        """Verifica se o endpoint público cacheia o response."""
        url = f'/api/public/emergency/{self.ep.public_token}/'

        # Primeira chamada: cache miss
        self.client.force_authenticate(user=None)
        r1 = self.client.get(url)
        self.assertEqual(r1.status_code, status.HTTP_200_OK)

        cache_key = key_public_profile(self.ep.public_token)
        self.assertIsNotNone(cache.get(cache_key))

        # Altera no banco direto (sem signal) e verifica que ainda retorna o cache antigo
        EmergencyProfile.all_objects.filter(id=self.ep.id).update(blood_type='A+')
        r2 = self.client.get(url)
        self.assertEqual(r2.data['blood_type'], 'O+')  # valor cacheado

    def test_invalidation_on_profile_update(self):
        """Ao atualizar o EmergencyProfile, o cache deve ser invalidado."""
        url = f'/api/public/emergency/{self.ep.public_token}/'
        self.client.force_authenticate(user=None)
        self.client.get(url)  # popula cache

        # Atualiza via ORM (dispara signal)
        self.ep.blood_type = 'A+'
        self.ep.save()

        # Próxima requisição deve buscar do banco
        r = self.client.get(url)
        self.assertEqual(r.data['blood_type'], 'A+')

    def test_invalidation_on_contact_creation(self):
        """Criação de contato invalida o cache público."""
        url = f'/api/public/emergency/{self.ep.public_token}/'
        self.client.force_authenticate(user=None)
        r1 = self.client.get(url)
        self.assertEqual(len(r1.data['contacts']), 0)

        # Cria contato (dispara signal)
        EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria',
            phone_number='+5511999999999',
        )

        r2 = self.client.get(url)
        self.assertEqual(len(r2.data['contacts']), 1)

    def test_token_cached(self):
        """Token é cacheado após primeira chamada."""
        self.client.force_authenticate(user=self.user)
        url = f'/api/emergency/profiles/{self.profile.id}/token/'

        self.client.get(url)
        self.assertIsNotNone(cache.get(key_token(self.profile.id)))