import json
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import UserDevice, Profile, ConsentRecord

User = get_user_model()

class SocialLoginViewTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = '/api/auth/social/login/'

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
        self.assertIn('vitaly_fingerprint', response.cookies)

        # Verifica se o dispositivo foi criado
        self.assertTrue(UserDevice.objects.filter(user=user).exists())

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