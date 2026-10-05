from unittest.mock import patch, MagicMock
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from apps.ai.tests.base import BaseAiTestCase
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.sharing.models import AccessAuditLog
from apps.ai.services.internal_client import AiUnavailable
from apps.users.models import User


@override_settings(AI_INTERNAL_TOKEN='x' * 48)
class ChatApiTests(BaseAiTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = reverse('ai-chat', args=[self.profile.pk])
        self.consent_url = reverse('ai-consent', args=[self.profile.pk])

    def grant(self):
        return self.client.post(self.consent_url, {'granted': True, 'terms_version': 'ai-dev-v1'})

    def test_authentication_required(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.post(self.url, {'message': 'Olá'}).status_code, [401, 403])

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    def test_no_implicit_consent(self, generate):
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 403)
        generate.assert_not_called()

    def test_explicit_consent_and_revocation(self):
        self.assertEqual(self.grant().status_code, 200)
        self.assertTrue(AiConsent.objects.filter(user=self.user, profile=self.profile, revoked_at=None).exists())
        self.assertEqual(self.client.post(self.consent_url, {'granted': False, 'terms_version': 'ai-dev-v1'}).status_code, 200)
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 403)

    def test_consent_version_rejected(self):
        self.assertEqual(self.client.post(self.consent_url, {'granted': True, 'terms_version': 'old'}).status_code, 400)
        self.assertFalse(AiConsent.objects.exists())

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    def test_other_user_cannot_access_profile(self, generate):
        stranger = User.objects.create_user(email='stranger@example.com', password='synthetic-password')
        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 404)
        self.assertEqual(self.grant().status_code, 404)
        generate.assert_not_called()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_chat_history_context_and_audit(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        def reply(payload):
            self.assertNotIn('full_name', payload['context'])
            self.assertNotIn('cpf', payload['context'])
            self.assertEqual(payload['context'], {'allergies': [], 'medications': []})
            return {'request_id': payload['request_id'], 'answer': 'Simulado', 'provider': 'mock',
                    'model': 'mock', 'simulated': True, 'cached': False}
        generate.side_effect = reply
        response = self.client.post(self.url, {'message': 'Mensagem fictícia'})
        self.assertEqual(response.status_code, 200, response.data)
        chat = AiAssistantChat.objects.get(pk=response.data['chat_id'])
        self.assertEqual(len(chat.chat_history), 2)
        response2 = self.client.post(self.url, {'message': 'Outra', 'chat_id': str(chat.pk)})
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(len(generate.call_args.args[0]['messages']), 3)
        chat.refresh_from_db()
        self.assertEqual(len(chat.chat_history), 4)
        history = self.client.get(reverse('ai-chat-history', args=[self.profile.pk, chat.pk]))
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.data['messages']), 4)
        self.assertTrue(AccessAuditLog.objects.filter(resource_type='ai_chat', action='VISUALIZACAO').exists())

    @patch('apps.ai.services.ai_assistant_chat_service.generate', side_effect=AiUnavailable)
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_failure_does_not_persist_partial_chat(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        response = self.client.post(self.url, {'message': 'Olá'})
        self.assertEqual(response.status_code, 503)
        self.assertFalse(AiAssistantChat.objects.exists())
        redis.from_url.return_value.lock.return_value.release.assert_called_once()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_concurrent_request_rejected(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = False
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 400)
        generate.assert_not_called()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_revoked_during_provider_call_is_not_saved(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        def revoke(payload):
            from django.utils import timezone
            AiConsent.objects.update(revoked_at=timezone.now())
            return {'request_id': payload['request_id'], 'answer': 'Mock', 'provider': 'mock', 'model': 'mock', 'simulated': True}
        generate.side_effect = revoke
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 403)
        self.assertFalse(AiAssistantChat.objects.exists())

    def test_emergency_only_and_deleted_caregiver_denied(self):
        from apps.records.models import CaregiverLink
        caregiver = User.objects.create_user(email='caregiver@example.com', password='synthetic-password')
        link = CaregiverLink.objects.create(caregiver_user=caregiver, dependent_profile=self.profile,
                                            status='ATIVO', permission_level='APENAS_EMERGENCIA')
        self.client.force_authenticate(caregiver)
        self.assertEqual(self.grant().status_code, 404)
        link.permission_level = 'VISUALIZACAO'; link.save()
        self.assertEqual(self.grant().status_code, 200)
        link.delete()
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 404)

    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_redis_failure_closed(self, redis):
        from redis.exceptions import ConnectionError
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.side_effect = ConnectionError('synthetic')
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 503)
        self.assertFalse(AiAssistantChat.objects.exists())
