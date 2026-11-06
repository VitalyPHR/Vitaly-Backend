import json
import pytest
from app.core.config import routes, readiness


@pytest.mark.parametrize('configured', [
    {},
    [None],
    [{'provider': 'openai'}],
    [{'provider': 'unsupported', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://example.com'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'http://example.com'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://example.com:invalid'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://example.com:0'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://user:secret@example.com'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://example.com?key=secret'}],
    [{'provider': 'openai', 'model': 'm', 'key_env': 'literal-secret', 'base_url': 'https://example.com'}],
    [{'provider': 'openai', 'model': None, 'key_env': 'KEY', 'base_url': 'https://example.com'}],
])
def test_invalid_routes_rejected(configured, monkeypatch):
    monkeypatch.setenv('AI_ROUTES', json.dumps(configured))
    with pytest.raises(ValueError):
        routes()


def test_duplicate_routes_rejected(monkeypatch):
    route = {'provider': 'openai', 'model': 'm', 'key_env': 'KEY', 'base_url': 'https://example.com'}
    monkeypatch.setenv('AI_ROUTES', json.dumps([route, route]))
    with pytest.raises(ValueError):
        routes()


def test_readiness_does_not_expose_keys(monkeypatch):
    monkeypatch.setenv('AI_ROUTES', '[{"provider":"openai","model":"synthetic-model","key_env":"SYNTHETIC_KEY","base_url":"https://example.com"}]')
    monkeypatch.delenv('SYNTHETIC_KEY', raising=False)
    assert readiness()['ready_for_live'] is False
    monkeypatch.setenv('SYNTHETIC_KEY', 'synthetic-secret-not-for-output')
    result = readiness()
    assert result['ready_for_live'] is True
    assert result['routes'][0]['key_configured'] is True
    assert 'synthetic-secret-not-for-output' not in json.dumps(result)
