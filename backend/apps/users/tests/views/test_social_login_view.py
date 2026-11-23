from unittest.mock import Mock, patch

from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialAccount, SocialApp
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.db import DatabaseError
from django.test import RequestFactory, TestCase, override_settings
from requests import Timeout
from rest_framework import status

from apps.users.models import ConsentRecord, Profile, UserDevice

User = get_user_model()


@override_settings(SOCIALACCOUNT_PROVIDERS={})
class SocialLoginViewTest(TestCase):
    url = '/api/auth/social/login/'

    def setUp(self):
        self.social_app = SocialApp.objects.create(
            provider='google', name='Google', client_id='test-client', secret='test-secret',
        )
        self.social_app.sites.add(Site.objects.get_current())
        self.google = self.enterContext(
            patch('apps.users.social_adapter.DefaultSocialAccountAdapter.get_requests_session')
        ).return_value

    def mock_google(self, email, *, subject='google-user', client_id='test-client', expires_in=300, verified=True):
        self.google.get.side_effect = [
            Mock(ok=True, status_code=200, json=Mock(return_value={
                'id': subject, 'email': email, 'verified_email': verified,
            })),
            Mock(ok=True, status_code=200, json=Mock(return_value={
                'audience': client_id, 'issued_to': client_id, 'user_id': subject, 'expires_in': expires_in,
            })),
        ]

    def login(self):
        return self.client.post(
            self.url, {'provider': 'google', 'access_token': 'test-token'}, content_type='application/json',
        )

    def test_google_app_resolves_to_admin_configuration(self):
        request = RequestFactory().post(self.url)
        app = get_adapter(request).get_app(request, provider='google')
        self.assertEqual(app.pk, self.social_app.pk)

    def test_google_login_reports_existing_unlinked_other_domain_email(self):
        user = User.objects.create_user(email='admin@example.com')
        self.mock_google(user.email)

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT, response.data)
        self.assertEqual(response.data['code'], 'social_account_conflict')
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())
        self.assertNotIn('vitaly_access', response.cookies)

    def test_verified_gmail_links_existing_admin_and_allows_repeat_login(self):
        user = User.objects.create_superuser(email='social-admin@gmail.com', password='test-password')
        for _ in range(2):
            self.mock_google(user.email)
            response = self.login()
            self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
            self.assertEqual(response.data['user']['id'], str(user.pk))
            self.assertTrue(response.data['profile_setup_required'])
            self.assertIn('vitaly_access', response.cookies)

        self.assertEqual(SocialAccount.objects.get(uid='google-user').user_id, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password('test-password'))

    def test_access_token_for_wrong_client_or_expired_cannot_link_admin(self):
        user = User.objects.create_superuser(email='wrong-client@gmail.com', password='test-password')
        for claims in [{'client_id': 'another-client'}, {'expires_in': 0}]:
            with self.subTest(claims=claims):
                self.mock_google(user.email, **claims)
                response = self.login()
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
                self.assertEqual(response.data['code'], 'social_token_invalid')
                self.assertNotIn('vitaly_access', response.cookies)

        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    def test_unverified_gmail_cannot_link_existing_account(self):
        user = User.objects.create_user(email='unverified@gmail.com')
        self.mock_google(user.email, verified=False)
        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT, response.data)
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    def test_google_session_can_refresh_with_its_fingerprint(self):
        self.mock_google('refresh@example.com')
        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        response = self.client.post('/api/auth/token/refresh/')

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn('vitaly_access', response.cookies)

    def test_google_login_recognizes_existing_legacy_provider_id(self):
        user = User.objects.create_user(email='returning@example.com')
        account = SocialAccount.objects.create(user=user, provider='Google', uid='returning-google-id')
        self.mock_google(user.email, subject=account.uid)

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data['user']['id'], str(user.pk))
        self.assertEqual(SocialAccount.objects.get(uid=account.uid).pk, account.pk)

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': 'env-client', 'secret': 'env-secret'}},
    })
    def test_environment_app_takes_priority_and_new_user_needs_profile(self):
        self.mock_google('new@example.com', client_id='env-client')
        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data['profile_setup_required'])
        user = User.objects.get(email='new@example.com')
        self.assertFalse(Profile.objects.filter(owner_user=user).exists())
        self.assertFalse(ConsentRecord.objects.filter(user=user).exists())

    def test_deactivated_linked_account_cannot_start_session(self):
        user = User.objects.create_user(email='disabled@example.com', is_active=False)
        account = SocialAccount.objects.create(user=user, provider='google', uid='google-user')
        self.mock_google(user.email, subject=account.uid)
        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN, response.data)
        self.assertNotIn('vitaly_access', response.cookies)
        self.assertFalse(UserDevice.objects.filter(user=user).exists())

    @patch('apps.users.views.custom_social_login_view.log_audit_action', side_effect=DatabaseError)
    def test_session_failure_rolls_back_google_registration(self, mock_audit):
        self.mock_google('rollback@gmail.com')

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR, response.data)
        self.assertEqual(response.data['code'], 'social_login_failed')
        self.assertFalse(User.objects.filter(email='rollback@gmail.com').exists())
        self.assertFalse(SocialAccount.objects.filter(uid='google-user').exists())
        self.assertFalse(UserDevice.objects.exists())

    def test_login_requires_token(self):
        response = self.client.post(self.url, {'provider': 'google'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'social_request_invalid')

    def test_login_rejects_unsupported_provider(self):
        response = self.client.post(self.url, {'provider': 'github', 'access_token': 'fake'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'social_provider_unsupported')

    def test_configuration_failure_is_not_an_invalid_token(self):
        self.social_app.delete()

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data['code'], 'social_configuration')
        self.google.get.assert_not_called()

    def test_google_network_and_provider_errors_are_temporary(self):
        for failure in [Timeout(), Mock(ok=False, status_code=503)]:
            with self.subTest(failure=failure):
                self.google.get.side_effect = [failure]
                response = self.login()
                self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
                self.assertEqual(response.data['code'], 'social_unavailable')
                self.assertNotIn('vitaly_access', response.cookies)

    def test_google_rejected_credentials_are_reported(self):
        self.google.get.side_effect = [Mock(ok=False, status_code=401)]

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'social_token_invalid')
