""" Rode esse comando pra rodar o teste :docker-compose exec backend python manage.py test apps.users.tests.views.test_social_login_view -v 2 """

import json
from unittest.mock import patch, MagicMock
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from rest_framework.test import APIClient
from rest_framework import status
from allauth.socialaccount.models import SocialApp
from apps.users.models import UserDevice, Profile, ConsentRecord

User = get_user_model()

@override_settings(SOCIALACCOUNT_PROVIDERS={})
class SocialLoginViewTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/auth/social/login/'

        # ============================================================
        # CRIA O SOCIALAPP NO BANCO DE TESTES
        # ============================================================
        self.site = Site.objects.get_current()
        self.social_app = SocialApp.objects.create(
            provider='google',
            name='Google',
            client_id='test_client_id',
            secret='test_secret',
        )
        self.social_app.sites.add(self.site)

    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter.complete_login')
    def test_login_success_with_mock(self, mock_complete_login):
        """
        TESTE SEM CHAMAR O GOOGLE DE VERDADE!
        O mock simula uma resposta bem-sucedida do Google.
        """
        # Cria um usuário falso que o mock vai retornar
        user = User.objects.create_user(
            email='teste@mock.com',
            password='senha123'
        )

        # Cria um objeto "social_login" falso
        social_login_fake = MagicMock()
        social_login_fake.user = user
        social_login_fake.account.pk = 1
        social_login_fake.account.extra_data = {
            'given_name': 'Teste',
            'family_name': 'Mock',
            'gender': 'male',
            'birthday': '1990-01-01'
        }

        # Configura o mock para retornar esse objeto falso
        mock_complete_login.return_value = social_login_fake

        # Simula a requisição do front-end
        response = self.client.post(self.url, {
            'provider': 'google',
            'access_token': 'token_falso_qualquer'
        }, format='json')

        # Validações
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['email'], 'teste@mock.com')

        # Verifica se o cookie foi criado
        self.assertIn('vitaly_access', response.cookies)
        self.assertFalse(response.data['user']['profile_setup_required'])

    def test_login_missing_token(self):
        """Testa se retorna erro quando não envia access_token."""
        response = self.client.post(self.url, {
            'provider': 'google'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('token são obrigatórios', response.data['detail'])

    def test_login_invalid_provider(self):
        """Testa se retorna erro para provider não suportado."""
        response = self.client.post(self.url, {
            'provider': 'github',
            'access_token': 'fake'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('não suportado', response.data['detail'])

    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter.complete_login')
    def test_login_with_invalid_token_raises_error(self, mock_complete_login):
        """Testa se retorna erro quando o token é inválido (simula exceção)."""
        # Configura o mock para lançar uma exceção (simula token inválido)
        mock_complete_login.side_effect = Exception('Token inválido')

        response = self.client.post(self.url, {
            'provider': 'google',
            'access_token': 'token_expirado'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Token inválido', response.data['detail'])

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': 'synthetic-client', 'secret': 'synthetic-secret'}}
    })
    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._fetch_user_info')
    def test_login_with_settings_without_database_app(self, mock_user_info):
        from allauth.socialaccount.models import SocialAccount

        self.social_app.delete()
        mock_user_info.return_value = {
            'sub': 'synthetic-google-id',
            'email': 'synthetic@example.com',
            'email_verified': True,
            'given_name': 'Synthetic',
            'family_name': 'User',
        }
        response = self.client.post(self.url, {
            'provider': 'google', 'access_token': 'synthetic-token'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn('vitaly_access', response.cookies)
        self.assertTrue(SocialAccount.objects.filter(uid='synthetic-google-id').exists())
        self.assertTrue(response.data['user']['profile_setup_required'])
        self.assertFalse(Profile.objects.filter(owner_user__email='synthetic@example.com').exists())
        self.assertFalse(SocialApp.objects.filter(provider='google').exists())

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': 'synthetic-client', 'secret': 'synthetic-secret'}}
    })
    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._fetch_user_info')
    def test_environment_credentials_take_precedence_over_database(self, mock_user_info):
        from allauth.socialaccount.adapter import get_adapter

        mock_user_info.return_value = {
            'sub': 'environment-google-id', 'email': 'environment@example.com',
            'email_verified': True,
        }
        response = self.client.post(self.url, {
            'provider': 'google', 'access_token': 'synthetic-token'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        app = get_adapter().get_app(response.wsgi_request, 'google')
        self.assertEqual(app.client_id, 'synthetic-client')
        self.assertIsNone(app.pk)
        self.assertTrue(SocialApp.objects.filter(pk=self.social_app.pk).exists())

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': '', 'secret': ''}}
    })
    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._fetch_user_info')
    def test_empty_environment_credentials_use_database(self, mock_user_info):
        mock_user_info.return_value = {
            'sub': 'database-google-id', 'email': 'database@example.com',
            'email_verified': True,
        }
        response = self.client.post(self.url, {
            'provider': 'google', 'access_token': 'synthetic-token'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_ambiguous_database_configuration_is_rejected(self):
        extra = SocialApp.objects.create(
            provider='google', name='Duplicate', client_id='duplicate-client',
            secret='synthetic-secret',
        )
        extra.sites.add(self.site)
        response = self.client.post(self.url, {
            'provider': 'google', 'access_token': 'synthetic-token'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('vitaly_access', response.cookies)

    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._fetch_user_info')
    def test_inactive_and_deleted_accounts_cannot_login(self, mock_user_info):
        from allauth.socialaccount.models import SocialAccount
        from django.utils import timezone

        mock_user_info.return_value = {
            'sub': 'blocked-google-id', 'email': 'blocked@example.com',
            'email_verified': True,
        }
        user = User.objects.create_user(email='blocked@example.com', is_active=False)
        SocialAccount.objects.create(user=user, provider='google', uid='blocked-google-id')
        for deleted in (False, True):
            with self.subTest(deleted=deleted):
                user.is_active = deleted
                user.deleted_at = timezone.now() if deleted else None
                user.save()
                response = self.client.post(self.url, {
                    'provider': 'google', 'access_token': 'synthetic-token'
                }, format='json')
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN, response.data)
                self.assertNotIn('vitaly_access', response.cookies)
                self.assertFalse(UserDevice.objects.filter(user=user).exists())

    @patch('allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter.complete_login')
    def test_provider_errors_do_not_expose_token_in_logs(self, mock_login):
        mock_login.side_effect = Exception('secret-token-example')
        with self.assertLogs('apps.users.views.custom_social_login_view', level='WARNING') as logs:
            response = self.client.post(self.url, {
                'provider': 'google', 'access_token': 'synthetic-token'
            }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('secret-token-example', ' '.join(logs.output))
