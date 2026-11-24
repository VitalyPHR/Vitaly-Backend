from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.models import ConsentRecord, ConsentType, PasswordResetToken, Profile, ProfileTypes

User = get_user_model()


class PasswordRecoveryTest(TestCase):
    def test_change_requires_current_password_for_account_with_password(self):
        user = User.objects.create_user(email='change@example.com', password='previous-password')
        client = APIClient()
        client.force_authenticate(user)
        url = '/api/auth/password/change/'
        payload = {
            'new_password1': 'A-stronger-password-56!',
            'new_password2': 'A-stronger-password-56!',
        }
        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('old_password', response.data)

        payload['old_password'] = 'previous-password'
        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        user.refresh_from_db()
        self.assertTrue(user.check_password(payload['new_password1']))

    def test_reset_consumes_link_and_blacklists_previous_refresh_token(self):
        user = User.objects.create_user(email='recovery@example.com', password='previous-password')
        reset_token = PasswordResetToken.generate_token(user)
        refresh_token = RefreshToken.for_user(user)
        payload = {
            'token': reset_token.token,
            'new_password1': 'A-stronger-password-56!',
            'new_password2': 'A-stronger-password-56!',
        }
        url = '/api/auth/password/reset/confirm/'
        client = APIClient()

        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        user.refresh_from_db()
        self.assertTrue(user.check_password(payload['new_password1']))
        self.assertTrue(BlacklistedToken.objects.filter(token__jti=refresh_token['jti']).exists())

        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('token', response.data)


class SocialProfileSetupTest(TestCase):
    def test_linked_dependent_keeps_existing_profile(self):
        user = User.objects.create_user(email='dependent@example.com')
        owner = User.objects.create_user(email='guardian@example.com')
        profile = Profile.objects.create(
            owner_user=owner,
            linked_user=user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name='Dependente de Teste',
            gender_biologic='M',
            date_of_birth='2012-07-08',
        )
        client = APIClient()
        client.force_authenticate(user)

        response = client.get('/api/auth/user/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['profile_setup_required'])
        self.assertEqual(str(response.data['profile']['id']), str(profile.pk))

    def test_profile_and_consent_are_created_only_after_explicit_acceptance(self):
        user = User.objects.create_user(email='profile@example.com')
        client = APIClient()
        client.force_authenticate(user)
        url = '/api/auth/social/complete-profile/'
        payload = {
            'full_name': 'Usuário de Teste',
            'gender_biologic': 'M',
            'date_of_birth': '1990-07-08',
            'terms_accepted': True,
            'privacy_accepted': True,
            'health_data_accepted': False,
        }

        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Profile.objects.filter(owner_user=user).exists())
        self.assertFalse(ConsentRecord.objects.filter(user=user).exists())

        payload['health_data_accepted'] = True
        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        profile = Profile.objects.get(owner_user=user, profile_type=ProfileTypes.TITULAR)
        self.assertEqual(profile.full_name, payload['full_name'])
        self.assertEqual(str(profile.date_of_birth), payload['date_of_birth'])
        self.assertCountEqual(
            ConsentRecord.objects.filter(user=user).values_list('consent_type', flat=True),
            [ConsentType.TERMOS_DE_USO, ConsentType.DADOS_SENSIVEIS_SAUDE],
        )

        response = client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(ConsentRecord.objects.filter(user=user).count(), 2)
