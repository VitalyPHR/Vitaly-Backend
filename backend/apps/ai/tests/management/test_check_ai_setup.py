import json
from io import StringIO
from unittest.mock import patch
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings


@override_settings(AI_INTERNAL_TOKEN='x' * 48, AI_SERVICE_URL='http://ia:8001')
class CheckAiSetupTests(SimpleTestCase):
    @patch('apps.ai.management.commands.check_ai_setup.urlopen')
    def test_reports_missing_keys_without_provider_call(self, open_url):
        open_url.return_value.__enter__.return_value.read.return_value = json.dumps({
            'status': 'healthy', 'mode': 'mock', 'ready_for_live': False,
            'routes': [{'provider': 'openai', 'model': 'synthetic', 'key_configured': False}],
        }).encode()
        output = StringIO()
        call_command('check_ai_setup', stdout=output)
        self.assertIn('chave faltante', output.getvalue())
        self.assertNotIn('x' * 48, output.getvalue())
        self.assertTrue(open_url.call_args.args[0].full_url.endswith('/api/v1/ai/health'))

    @patch('apps.ai.management.commands.check_ai_setup.urlopen')
    def test_connection_failure_is_controlled(self, open_url):
        from urllib.error import URLError
        open_url.side_effect = URLError('synthetic-secret')
        with self.assertRaises(CommandError) as caught:
            call_command('check_ai_setup')
        self.assertNotIn('synthetic-secret', str(caught.exception))
