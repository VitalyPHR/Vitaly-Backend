from unittest.mock import patch, MagicMock

from django.test import TestCase, override_settings
from django.core.cache import cache

import requests

from apps.treatments.services.interaction_fallback_service import (
    check_interactions_fallback,
    _cache_key,
)


CRF_URL = 'https://crf-mg.test'


def _mock_response(status_code=200, json_data=None, text=''):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data if json_data is not None else {}
    resp.text = text
    return resp


class FallbackDisabledTest(TestCase):
    """Fallback deve ser no-op quando não configurado."""

    @override_settings(CRF_MG_API_URL='', CRF_MG_API_KEY='')
    def test_disabled_when_no_key(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            result = check_interactions_fallback('Ibuprofeno', 'Varfarina')
            self.assertEqual(result, [])
            mock_post.assert_not_called()

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='')
    def test_disabled_when_key_empty(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            result = check_interactions_fallback('Ibuprofeno', 'Varfarina')
            self.assertEqual(result, [])
            mock_post.assert_not_called()


class FallbackValidationTest(TestCase):
    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def setUp(self):
        cache.clear()

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_empty_input_returns_empty(self):
        self.assertEqual(check_interactions_fallback('', 'Varfarina'), [])
        self.assertEqual(check_interactions_fallback('Ibuprofeno', ''), [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_same_principle_returns_empty(self):
        self.assertEqual(check_interactions_fallback('Ibuprofeno', 'ibuprofeno'), [])


class FallbackHTTPTest(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_successful_response(self):
        payload = {
            'interactions': [
                {'severity': 'Major', 'description': 'Risco de sangramento'},
                {'severity': 'Moderate', 'description': 'Reduz eficácia'},
            ]
        }
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, payload)
            result = check_interactions_fallback('Ibuprofeno', 'Varfarina')

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]['severity'], 'GRAVE')
        self.assertEqual(result[0]['source'], 'crf-mg')
        self.assertEqual(result[1]['severity'], 'MODERADA')

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_404_returns_empty(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(404)
            result = check_interactions_fallback('A', 'B')
        self.assertEqual(result, [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_500_returns_empty(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(500, text='Internal Server Error')
            result = check_interactions_fallback('A', 'B')
        self.assertEqual(result, [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_timeout_returns_empty(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.side_effect = requests.Timeout('timeout')
            result = check_interactions_fallback('A', 'B')
        self.assertEqual(result, [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_connection_error_returns_empty(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.side_effect = requests.ConnectionError('boom')
            result = check_interactions_fallback('A', 'B')
        self.assertEqual(result, [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_invalid_json_returns_empty(self):
        resp = MagicMock()
        resp.status_code = 200
        resp.json.side_effect = ValueError('nope')
        resp.text = 'not json'
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = resp
            result = check_interactions_fallback('A', 'B')
        self.assertEqual(result, [])

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_payload_and_headers(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, {'interactions': []})
            check_interactions_fallback('Ibuprofeno', 'Varfarina')

            _, kwargs = mock_post.call_args
            self.assertEqual(kwargs['json'], {'drug_a': 'Ibuprofeno', 'drug_b': 'Varfarina'})
            self.assertEqual(kwargs['headers']['Authorization'], 'Bearer test-key')
            self.assertEqual(kwargs['timeout'], 5)


class FallbackCacheTest(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_cache_hit_avoids_http(self):
        payload = {'interactions': [{'severity': 'Major', 'description': 'X'}]}
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, payload)
            r1 = check_interactions_fallback('Ibuprofeno', 'Varfarina')
            r2 = check_interactions_fallback('Ibuprofeno', 'Varfarina')

        self.assertEqual(r1, r2)
        self.assertEqual(mock_post.call_count, 1)  # só a primeira chamou HTTP

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_cache_key_is_order_independent(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, {'interactions': []})
            check_interactions_fallback('Ibuprofeno', 'Varfarina')
            check_interactions_fallback('Varfarina', 'Ibuprofeno')

        self.assertEqual(mock_post.call_count, 1)
        self.assertEqual(_cache_key('A', 'B'), _cache_key('B', 'A'))

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_cache_stores_empty_results(self):
        """Resultado vazio também é cacheado (evita repetir consultas negativas)."""
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, {'interactions': []})
            check_interactions_fallback('A', 'B')
            check_interactions_fallback('A', 'B')

        self.assertEqual(mock_post.call_count, 1)

    @override_settings(CRF_MG_API_URL=CRF_URL, CRF_MG_API_KEY='test-key')
    def test_cache_does_not_break_after_clear(self):
        with patch('apps.treatments.services.interaction_fallback_service.requests.post') as mock_post:
            mock_post.return_value = _mock_response(200, {'interactions': []})
            check_interactions_fallback('A', 'B')
            cache.clear()
            check_interactions_fallback('A', 'B')

        self.assertEqual(mock_post.call_count, 2)