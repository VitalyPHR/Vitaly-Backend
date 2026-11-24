import hashlib
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from apps.ai.tests.base import BaseAiTestCase
from apps.users.models import UserDevice


class AiJwtSessionTests(BaseAiTestCase):
    """Login/refresh reais no Django; nenhum token externo ou provider é utilizado."""

    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.consent_url = f'/api/v1/ai/profiles/{self.profile.pk}/consent/'

    def login(self, client=None, secure=True):
        client = client or self.client
        response = client.post('/api/auth/login/',
                               {'email': self.user.email, 'password': 'password123'},
                               format='json', secure=secure)
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def grant(self):
        return self.client.post(self.consent_url, {'granted': True, 'terms_version': 'ai-dev-v1'},
                                format='json', secure=True)

    def test_login_and_rotated_refresh_keep_fingerprint_and_access(self):
        login = self.login()
        raw = login.cookies['vitaly_fingerprint'].value
        expected = hashlib.sha256(raw.encode()).hexdigest()
        original_refresh = login.cookies['vitaly_refresh'].value
        self.assertEqual(AccessToken(login.cookies['vitaly_access'].value)['fingerprint_hash'], expected)
        self.assertEqual(RefreshToken(original_refresh)['fingerprint_hash'], expected)
        self.assertEqual(self.grant().status_code, 200)
        refresh = self.client.post('/api/auth/token/refresh/', {}, secure=True)
        self.assertEqual(refresh.status_code, 200, refresh.data)
        self.assertTrue(refresh.cookies['vitaly_access']['secure'])
        self.assertTrue(refresh.cookies['vitaly_refresh']['secure'])
        self.assertEqual(
            refresh.cookies['vitaly_access']['samesite'], login.cookies['vitaly_access']['samesite']
        )
        self.assertEqual(AccessToken(refresh.cookies['vitaly_access'].value)['fingerprint_hash'], expected)
        self.assertEqual(RefreshToken(refresh.cookies['vitaly_refresh'].value)['fingerprint_hash'], expected)
        self.assertEqual(self.grant().status_code, 200)
        self.client.cookies['vitaly_refresh'] = original_refresh
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_cannot_use_another_valid_session_fingerprint(self):
        first = self.login()
        second_client = APIClient()
        second = self.login(second_client)
        self.client.cookies['vitaly_refresh'] = first.cookies['vitaly_refresh'].value
        self.client.cookies['vitaly_fingerprint'] = second.cookies['vitaly_fingerprint'].value
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_missing_fingerprint_is_denied(self):
        self.login()
        del self.client.cookies['vitaly_fingerprint']
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_missing_or_malformed_claim_is_denied_without_server_error(self):
        login = self.login()
        original = login.cookies['vitaly_refresh'].value
        for claim in (None, 123, 'hash-inválido'):
            with self.subTest(claim=claim):
                token = RefreshToken(original)
                if claim is None:
                    del token['fingerprint_hash']
                else:
                    token['fingerprint_hash'] = claim
                self.client.cookies['vitaly_refresh'] = str(token)
                self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_revoked_device_is_denied(self):
        self.login()
        UserDevice.objects.filter(user=self.user).update(is_active=False)
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_inactive_user_is_denied(self):
        self.login()
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_refresh_deleted_user_is_denied(self):
        self.login()
        self.user.delete()
        self.assertEqual(self.client.post('/api/auth/token/refresh/', {}).status_code, 401)

    def test_http_refresh_cookie_is_not_marked_secure_in_local_development(self):
        self.login(secure=False)
        refresh = self.client.post('/api/auth/token/refresh/', {}, secure=False)
        self.assertEqual(refresh.status_code, 200, refresh.data)
        self.assertFalse(refresh.cookies['vitaly_access']['secure'])
