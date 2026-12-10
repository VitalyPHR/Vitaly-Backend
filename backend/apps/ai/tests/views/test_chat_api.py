import hashlib
from datetime import date
from rest_framework_simplejwt.tokens import AccessToken
from unittest.mock import patch
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from apps.ai.tests.base import BaseAiTestCase
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.sharing.models import AccessAuditLog
from apps.ai.services.internal_client import AiUnavailable
from apps.records.models import VaccinationRecord
from apps.users.models import Profile, ProfileTypes, User


@override_settings(AI_INTERNAL_TOKEN='x' * 48)
class ChatApiTests(BaseAiTestCase):
    def authenticate_user(self, user, transport='cookie'):
        # JWT assinado: passa pelo autenticador real, sem force_authenticate.
        raw_fingerprint = 'fingerprint-ficticio-teste-ia'
        token = AccessToken.for_user(user)
        token['fingerprint_hash'] = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
        self.client.credentials()
        self.client.cookies.clear()
        self.client.cookies['vitaly_fingerprint'] = raw_fingerprint
        if transport == 'header':
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        else:
            self.client.cookies['vitaly_access'] = str(token)
        return token

    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.authenticate_user(self.user)
        self.url = reverse('ai-chat', args=[self.profile.pk])
        self.consent_url = reverse('ai-consent', args=[self.profile.pk])

    def grant(self):
        return self.client.post(self.consent_url, {'granted': True, 'terms_version': 'ai-dev-v1'})

    def test_authentication_required(self):
        self.client.credentials()
        self.client.cookies.clear()
        self.assertIn(self.client.post(self.url, {'message': 'Olá'}).status_code, [401, 403])

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_record_questions_use_account_and_active_profile(self, redis, generate):
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        self.assertEqual(self.grant().status_code, 200)
        other = User.objects.create_user(email='other@example.com')
        for owner, name in [(self.user, 'Lia Demo'), (other, 'Outro Dependente')]:
            dependent = Profile.objects.create(
                owner_user=owner, full_name=name, profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
                gender_biologic=self.profile.gender_biologic, date_of_birth=date(2015, 1, 1),
            )
            VaccinationRecord.objects.create(
                profile=dependent, vaccine_name='Vacina de outro perfil', administered_at=date(2025, 1, 2),
            )
        VaccinationRecord.objects.create(
            profile=self.profile, vaccine_name='Influenza', dose_label='Dose anual', administered_at=date(2025, 4, 8),
        )
        for message, expected, excluded in [
            ('Quem são meus dependentes?', 'Lia Demo', 'Outro Dependente'),
            ('Quais vacinas estão registradas neste perfil?', 'Dose anual, 08/04/2025',
             'Vacina de outro perfil'),
        ]:
            with self.subTest(message=message):
                response = self.client.post(self.url, {'message': message}, format='json')
                self.assertEqual(response.status_code, 200, response.data)
                self.assertIn(expected, response.data['answer'])
                self.assertNotIn(excluded, response.data['answer'])
                self.assertEqual(response.data['provider'], 'vitaly')
        generate.assert_not_called()
        self.assertFalse(AiAssistantChat.objects.exists())

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    def test_no_implicit_consent(self, generate):
        self.assertEqual(self.client.post(self.url, {'message': 'Olá'}).status_code, 403)
        generate.assert_not_called()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    def test_removed_web_mode_is_rejected(self, generate):
        self.grant()
        response = self.client.post(self.url, {
            'message': 'O que é uma alergia?', 'mode': 'web',
            'web_acknowledged': True,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        generate.assert_not_called()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_profile_diagnosis_question_explains_scope_without_provider(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        response = self.client.post(self.url, {
            'message': 'Olá, quais são meus diagnósticos',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn('Não tenho acesso a diagnósticos clínicos', response.data['answer'])
        self.assertIn('alergias e tratamentos ativos', response.data['answer'])
        generate.assert_not_called()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_profile_chat_excludes_legacy_web_exchange(self, redis, generate):
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        generate.return_value = {
            'request_id': 'request-ficticio', 'answer': 'Resposta fictícia.',
            'provider': 'openai', 'model': 'openai/gpt-oss-20b',
            'simulated': False, 'cached': False,
        }
        chat = AiAssistantChat.objects.create(profile=self.profile, chat_history=[
            {'role': 'user', 'content': 'Pergunta web anterior', 'mode': 'web'},
            {'role': 'assistant', 'content': 'Resposta web anterior', 'mode': 'web'},
        ])

        profile = self.client.post(self.url, {
            'message': 'Quais alergias constam no cadastro?',
            'chat_id': str(chat.pk),
        }, format='json')
        self.assertEqual(profile.status_code, 200, profile.data)
        payload = generate.call_args.args[0]
        self.assertEqual(payload['messages'], [
            {'role': 'user', 'content': 'Quais alergias constam no cadastro?'},
        ])
        self.assertEqual(payload['context'], {'allergies': [], 'medications': []})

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
        self.authenticate_user(stranger)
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
        self.authenticate_user(caregiver)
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

    def assert_ai_endpoints_blocked(self, expected_status=403):
        chat = AiAssistantChat.objects.create(profile=self.profile, chat_history=[])
        history_url = reverse('ai-chat-history', args=[self.profile.pk, chat.pk])
        consent_count = AiConsent.objects.count()
        audit_count = AccessAuditLog.objects.count()
        with patch('apps.ai.views.ai_assistant_chat_view.send_message') as send:
            responses = [
                self.client.post(self.consent_url, {'granted': True, 'terms_version': 'ai-dev-v1'}),
                self.client.post(self.url, {'message': 'Fictício'}),
                self.client.get(history_url),
            ]
            for response in responses:
                self.assertEqual(response.status_code, expected_status, response.data)
            send.assert_not_called()
        self.assertEqual(AiConsent.objects.count(), consent_count)
        self.assertEqual(AccessAuditLog.objects.count(), audit_count)

    def test_missing_fingerprint_blocks_all_endpoints(self):
        del self.client.cookies['vitaly_fingerprint']
        self.assert_ai_endpoints_blocked()

    def test_mismatched_fingerprint_blocks_all_endpoints(self):
        self.client.cookies['vitaly_fingerprint'] = 'outro-fingerprint-ficticio'
        self.assert_ai_endpoints_blocked()

    def test_token_without_fingerprint_hash_blocks_all_endpoints(self):
        self.client.cookies['vitaly_access'] = str(AccessToken.for_user(self.user))
        self.assert_ai_endpoints_blocked()

    def test_invalid_token_blocks_all_endpoints(self):
        self.client.cookies['vitaly_access'] = 'jwt-invalido'
        self.assert_ai_endpoints_blocked(401)

    def test_expired_token_blocks_all_endpoints(self):
        from datetime import timedelta
        token = self.authenticate_user(self.user)
        token.set_exp(lifetime=timedelta(seconds=-1))
        self.client.cookies['vitaly_access'] = str(token)
        self.assert_ai_endpoints_blocked(401)

    def test_inactive_user_is_denied(self):
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        self.assert_ai_endpoints_blocked(401)

    def test_deleted_user_is_denied(self):
        from django.utils import timezone
        self.user.deleted_at = timezone.now()
        self.user.save(update_fields=['deleted_at'])
        self.assert_ai_endpoints_blocked(401)

    def test_bearer_header_and_fingerprint_allow_consent(self):
        self.authenticate_user(self.user, transport='header')
        self.assertEqual(self.grant().status_code, 200)
        del self.client.cookies['vitaly_fingerprint']
        self.assert_ai_endpoints_blocked()

    @patch('apps.ai.services.ai_assistant_chat_service.generate')
    @patch('apps.ai.services.ai_assistant_chat_service.Redis')
    def test_rate_limit_reaches_frontend_and_releases_lock(self, redis, generate):
        from apps.ai.services.internal_client import AiRateLimited
        self.grant()
        redis.from_url.return_value.lock.return_value.acquire.return_value = True
        generate.side_effect = AiRateLimited()
        response = self.client.post(self.url, {'message': 'Fictício'})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response['Retry-After'], '60')
        self.assertFalse(AiAssistantChat.objects.exists())
        redis.from_url.return_value.lock.return_value.release.assert_called_once()
