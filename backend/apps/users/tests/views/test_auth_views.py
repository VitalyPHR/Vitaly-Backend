import hashlib
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils.crypto import get_random_string
from rest_framework.test import APIClient
from rest_framework import status

from apps.users.models import UserDevice
from apps.sharing.models import AccessAuditLog, AuditAction

user = get_user_model()

class AuthFlowTest(TestCase):
    """Testa fluxo completo de autenticação: registro, login, refresh, logout"""

    def setUp(self):
        self.client = APIClient()
        self.register_url = '/api/auth/register/'
        self.login_url = '/api/auth/login/'
        self.refresh_url = '/api/auth/token/refresh/'
        self.logout_url = '/api/auth/logout/'
        self.user_data = {
            'email': 'teste@vitaly.com',
            'password1': 'senhaForte123',
            'password2': 'senhaForte123',
            'full_name': 'João Silva',
            'gender_biologic': 'M',
            'date_of_birth': '1990-01-01',
            'terms_accepted': True,
            'marketing_consent': False
        }

    # ------------------- REGISTRO -------------------
    def test_register_success(self):
        """Testa registro de novo usuário com sucesso"""
        response = self.client.post(self.register_url, self.user_data, format='json')
        print(response.data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(user.objects.count(), 1)
        user = user.objects.first()
        self.assertEqual(user.email, 'teste@vitaly.com')
        self.assertTrue(hasattr(user, 'profiles'))
        self.assertEqual(user.consents.count(), 2)  # termos + dados sensíveis

    def test_register_missing_fields(self):
        """Testa registro com campos obrigatórios faltando"""
        data = self.user_data.copy()
        del data['full_name']
        response = self.client.post(self.register_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('full_name', response.data)

    def test_register_duplicate_email(self):
        """Testa que não permite registrar com email já existente"""
        self.client.post(self.register_url, self.user_data, format='json')
        response = self.client.post(self.register_url, self.user_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_consent_records(self):
        """Testa criação dos consentimentos LGPD no registro"""
        self.client.post(self.register_url, self.user_data, format='json')
        user = user.objects.get(email='teste@vitaly.com')
        consents = user.consents.all()
        self.assertEqual(consents.count(), 2)
        consent_types = [c.consent_type for c in consents]
        self.assertIn('TERMOS_DE_USO', consent_types)
        self.assertIn('DADOS_SENSIVEIS_SAUDE', consent_types)

    def test_register_marketing_consent_optional(self):
        """Testa que consentimento de marketing é opcional"""
        data = self.user_data.copy()
        data['marketing_consent'] = True
        self.client.post(self.register_url, data, format='json')
        user = User.objects.get(email='teste@vitaly.com')
        self.assertEqual(user.consents.count(), 3)
        self.assertTrue(user.consents.filter(consent_type='COMUNICACAO_MARKETING').exists())

    # ------------------- LOGIN -------------------
    def test_login_success_and_cookies(self):
        """Testa login bem-sucedido, criação de cookies e dispositivo"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaForte123'}
        response = self.client.post(self.login_url, login_data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user', response.data)

        # Cookies
        self.assertIn('vitaly_access', response.cookies)
        self.assertIn('vitaly_refresh', response.cookies)
        self.assertIn('vitaly_fingerprint', response.cookies)
        self.assertTrue(response.cookies['vitaly_access'].get('httponly'))

        # Dispositivo
        user = User.objects.get(email='teste@vitaly.com')
        self.assertEqual(UserDevice.objects.filter(user=user).count(), 1)
        device = UserDevice.objects.first()
        self.assertIsNotNone(device.device_id)
        self.assertIsNotNone(device.fingerprint_hash)

    def test_login_invalid_credentials(self):
        """Testa login com credenciais inválidas"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaErrada'}
        response = self.client.post(self.login_url, login_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_fingerprint_mismatch(self):
        """Testa que o middleware bloqueia fingerprint inválido"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaForte123'}
        login_resp = self.client.post(self.login_url, login_data, format='json')
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        # Troca o fingerprint (simula outro dispositivo)
        self.client.cookies['vitaly_fingerprint'] = get_random_string(64)
        user_url = '/api/auth/user/'
        response = self.client.get(user_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('Fingerprint inválido', response.data.get('detail', ''))

    # ------------------- REFRESH -------------------
    def test_refresh_token_success(self):
        """Testa renovação do access token via refresh token"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaForte123'}
        login_resp = self.client.post(self.login_url, login_data, format='json')
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        refresh_resp = self.client.post(self.refresh_url, {}, format='json')
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        new_access = refresh_resp.cookies.get('vitaly_access')
        self.assertIsNotNone(new_access)
        self.assertNotEqual(new_access.value, login_resp.cookies.get('vitaly_access').value)

    def test_refresh_without_token(self):
        """Testa refresh sem token (cookie ausente)"""
        self.client.cookies.clear()
        response = self.client.post(self.refresh_url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        # A mensagem pode ser genérica, então verificamos o status apenas
        self.assertIn('autenticação', response.data.get('detail', '').lower())

    # ------------------- LOGOUT -------------------
    def test_logout_success_and_blacklist(self):
        """Testa logout: invalida refresh token e remove cookies"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaForte123'}
        login_resp = self.client.post(self.login_url, login_data, format='json')
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        logout_resp = self.client.post(self.logout_url, {}, format='json')
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        refresh_resp = self.client.post(self.refresh_url, {}, format='json')
        self.assertEqual(refresh_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_audit_log_created(self):
        """Testa criação de logs de auditoria no login e logout"""
        self.client.post(self.register_url, self.user_data, format='json')
        login_data = {'email': 'teste@vitaly.com', 'password': 'senhaForte123'}
        login_resp = self.client.post(self.login_url, login_data, format='json')
        user = user.objects.get(email='teste@vitaly.com')

        login_logs = AccessAuditLog.objects.filter(
            acting_user=user,
            action=AuditAction.LOGIN
        )
        self.assertTrue(login_logs.exists())

        self.client.post(self.logout_url, {}, format='json')

        logout_logs = AccessAuditLog.objects.filter(
            acting_user=user,
            action=AuditAction.LOGOUT
        )
        self.assertTrue(logout_logs.exists())