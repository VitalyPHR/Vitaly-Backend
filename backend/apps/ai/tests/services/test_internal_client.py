import json
from unittest.mock import patch, MagicMock
from django.test import SimpleTestCase, override_settings
from apps.ai.services.internal_client import generate, AiUnavailable


@override_settings(AI_INTERNAL_TOKEN='x' * 48, AI_SERVICE_URL='http://ia:8001')
class InternalClientTests(SimpleTestCase):
    @patch('apps.ai.services.internal_client.urlopen')
    def test_authenticated_contract(self, open_url):
        open_url.return_value.__enter__.return_value.read.return_value = json.dumps({
            'request_id': 'test', 'answer': 'Fictício', 'provider': 'mock', 'model': 'mock', 'simulated': True}).encode()
        self.assertEqual(generate({'request_id': 'test'})['answer'], 'Fictício')
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer ' + 'x' * 48)
        self.assertEqual(open_url.call_args.kwargs['timeout'], 45)

    @patch('apps.ai.services.internal_client.urlopen')
    def test_invalid_response_rejected(self, open_url):
        open_url.return_value.__enter__.return_value.read.return_value = b'{"request_id": "wrong"}'
        with self.assertRaises(AiUnavailable):
            generate({'request_id': 'test'})
