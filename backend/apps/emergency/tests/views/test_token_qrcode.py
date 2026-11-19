from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import EmergencyProfile, EmergencyContact

User = get_user_model()


class EmergencyTokenQRCodeTest(TestCase):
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
        self.token_url = reverse('emergency-profile-token', kwargs={'profile_id': str(self.profile.id)})
        self.qrcode_url = reverse('emergency-profile-qrcode', kwargs={'profile_id': str(self.profile.id)})

    # ============================================================
    # TOKEN
    # ============================================================
    def test_token_generates_when_missing(self):
        """Testa se o token é gerado ao ser solicitado pela primeira vez."""
        self.assertFalse(EmergencyProfile.objects.filter(profile=self.profile).exists())
        response = self.client.get(self.token_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('public_token', response.data)
        self.assertTrue(EmergencyProfile.objects.filter(profile=self.profile).exists())

    def test_token_returns_existing(self):
        """Testa se o token retornado é o mesmo já existente."""
        ep = EmergencyProfile.objects.create(profile=self.profile, public_token='tok_existente_123')
        response = self.client.get(self.token_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['public_token'], 'tok_existente_123')

    def test_token_unauthorized(self):
        """Outro usuário não pode obter o token."""
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        response = self.client.get(self.token_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # QR CODE
    # ============================================================
    def test_qrcode_returns_png(self):
        """Testa se o QR Code é retornado como PNG."""
        response = self.client.get(self.qrcode_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertGreater(len(response.content), 100)  # PNG tem bytes

    def test_qrcode_unauthorized(self):
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        response = self.client.get(self.qrcode_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # ACESSO PÚBLICO
    # ============================================================
    def test_public_access_with_valid_token(self):
        """Testa acesso público à ficha sem autenticação."""
        ep = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='tok_publico_abc',
            blood_type='O+',
            chronic_conditions_list='Hipertensão'
        )
        EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria',
            phone_number='+5511999999999'
        )

        from apps.records.models import Allergy
        Allergy.objects.create(profile=self.profile, allergen_name='Dipirona')

        # Remove autenticação
        self.client.force_authenticate(user=None)
        url = reverse('public-emergency-profile', kwargs={'token': 'tok_publico_abc'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['blood_type'], 'O+')
        self.assertEqual(response.data['allergies_list'], 'Dipirona')
        self.assertEqual(len(response.data['contacts']), 1)

    def test_public_access_invalid_token(self):
        """Token inexistente retorna 404."""
        self.client.force_authenticate(user=None)
        url = reverse('public-emergency-profile', kwargs={'token': 'token_falso'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_public_does_not_expose_sensitive_fields(self):
        """RN02: o endpoint público não deve expor campos sensíveis (exames, etc.)."""
        ep = EmergencyProfile.objects.create(
            profile=self.profile,
            public_token='tok_publico_rn02',
            blood_type='A+',
        )
        self.client.force_authenticate(user=None)
        url = reverse('public-emergency-profile', kwargs={'token': 'tok_publico_rn02'})
        response = self.client.get(url)
        # Campos que NÃO devem aparecer
        self.assertNotIn('id', response.data)
        self.assertNotIn('profile', response.data)
        self.assertNotIn('public_token', response.data)
