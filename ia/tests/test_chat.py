import json
from unittest.mock import AsyncMock
from uuid import uuid4
import httpx
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.models.chat import ChatRequest
from app.services.llm_service import generate, ProviderUnavailable
from app.core.config import Route
from app.services.clients import openai_client, gemini_client


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv('AI_INTERNAL_TOKEN', 't' * 48)
    monkeypatch.setenv('AI_MODE', 'mock')
    monkeypatch.setenv('AI_ROUTES', '[]')


@pytest.fixture
def redis():
    fake = AsyncMock()
    fake.get.return_value = None
    fake.exists.return_value = False
    fake.eval.return_value = 1
    return fake


def payload():
    return {'request_id': str(uuid4()), 'scope': str(uuid4()),
            'messages': [{'role': 'user', 'content': 'Dados inteiramente fictícios'}], 'context': {}}


def test_auth_and_mock(env, redis):
    with TestClient(app) as client:
        app.state.redis = redis
        assert client.post('/internal/chat', json=payload()).status_code == 401
        response = client.post('/internal/chat', json=payload(), headers={'Authorization': 'Bearer ' + 't' * 48})
        assert response.status_code == 200
        assert response.json()['simulated'] is True
        assert response.json()['provider'] == 'mock'
        assert client.get('/docs').status_code == 404


def test_rate_limit_and_validation(env, redis):
    with TestClient(app) as client:
        app.state.redis = redis
        headers = {'Authorization': 'Bearer ' + 't' * 48}
        redis.eval.return_value = 31
        assert client.post('/internal/chat', json=payload(), headers=headers).status_code == 429
        data = payload(); data['messages'][0]['role'] = 'system'
        assert client.post('/internal/chat', json=data, headers=headers).status_code == 422


@pytest.mark.asyncio
async def test_live_requires_keys(env, redis, monkeypatch):
    monkeypatch.setenv('AI_MODE', 'live')
    with pytest.raises(ProviderUnavailable):
        await generate(ChatRequest(**payload()), redis)


@pytest.mark.asyncio
async def test_fallback_circuit_and_cache(env, redis, monkeypatch):
    monkeypatch.setenv('AI_MODE', 'live')
    monkeypatch.setenv('ONE_KEY', 'synthetic-one')
    monkeypatch.setenv('TWO_KEY', 'synthetic-two')
    monkeypatch.setenv('AI_ROUTES', json.dumps([
        {'provider': 'openai', 'model': 'one', 'key_env': 'ONE_KEY', 'base_url': 'https://example.com/v1'},
        {'provider': 'gemini', 'model': 'two', 'key_env': 'TWO_KEY', 'base_url': 'https://example.com/v1beta'}]))
    primary = AsyncMock(side_effect=httpx.ConnectError('synthetic'))
    fallback = AsyncMock(return_value='Resposta fictícia')
    monkeypatch.setattr(openai_client, 'generate', primary)
    monkeypatch.setattr(gemini_client, 'generate', fallback)
    request = ChatRequest(**payload())
    result = await generate(request, redis)
    assert result.provider == 'gemini'
    assert redis.set.call_args_list[0].args[0].startswith('ai:circuit:')
    assert 'synthetic-one' not in redis.set.call_args_list[0].args[0]
    stored = redis.set.call_args_list[-1].args[1]
    redis.get.return_value = stored
    request.request_id = uuid4()
    result = await generate(request, redis)
    assert result.cached is True
    assert result.request_id == request.request_id
    assert fallback.await_count == 1


@pytest.mark.asyncio
async def test_open_circuit_skips_route(env, redis, monkeypatch):
    monkeypatch.setenv('AI_MODE', 'live')
    monkeypatch.setenv('ONE_KEY', 'synthetic')
    monkeypatch.setenv('AI_ROUTES', '[{"provider":"openai","model":"one","key_env":"ONE_KEY","base_url":"https://example.com/v1"}]')
    redis.exists.return_value = True
    client = AsyncMock()
    monkeypatch.setattr(openai_client, 'generate', client)
    with pytest.raises(ProviderUnavailable):
        await generate(ChatRequest(**payload()), redis)
    client.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize('provider', ['openai', 'gemini'])
async def test_provider_http_contract(provider, monkeypatch):
    real_client = httpx.AsyncClient
    def handler(request):
        body = json.loads(request.content)
        if provider == 'openai':
            assert request.headers['Authorization'] == 'Bearer synthetic'
            assert body['messages'][0]['role'] == 'system'
            return httpx.Response(200, json={'choices': [{'message': {'content': 'Fictício'}}]})
        assert request.headers['x-goog-api-key'] == 'synthetic'
        assert body['contents'][0]['role'] == 'user'
        assert 'systemInstruction' in body
        return httpx.Response(200, json={'candidates': [{'content': {'parts': [{'text': 'Fictício'}]}}]})
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    route = Route(provider, 'synthetic-model', 'KEY', 'https://example.com/v1')
    client = openai_client if provider == 'openai' else gemini_client
    assert await client.generate(route, 'synthetic', [{'role': 'user', 'content': 'Olá'}], 'Sistema') == 'Fictício'


@pytest.mark.asyncio
async def test_safety_rejection_does_not_fallback(env, redis, monkeypatch):
    from app.services.clients.errors import ContentRejected
    monkeypatch.setenv('AI_MODE', 'live')
    monkeypatch.setenv('ONE_KEY', 'synthetic-one')
    monkeypatch.setenv('TWO_KEY', 'synthetic-two')
    monkeypatch.setenv('AI_ROUTES', json.dumps([
        {'provider': 'openai', 'model': 'one', 'key_env': 'ONE_KEY', 'base_url': 'https://example.com/v1'},
        {'provider': 'gemini', 'model': 'two', 'key_env': 'TWO_KEY', 'base_url': 'https://example.com/v1beta'}]))
    monkeypatch.setattr(openai_client, 'generate', AsyncMock(side_effect=ContentRejected))
    fallback = AsyncMock()
    monkeypatch.setattr(gemini_client, 'generate', fallback)
    with pytest.raises(ProviderUnavailable):
        await generate(ChatRequest(**payload()), redis)
    fallback.assert_not_called()


def test_redis_unavailable_fails_closed(env, redis):
    from redis.exceptions import ConnectionError
    redis.eval.side_effect = ConnectionError('synthetic')
    with TestClient(app) as client:
        app.state.redis = redis
        response = client.post('/internal/chat', json=payload(), headers={'Authorization': 'Bearer ' + 't' * 48})
        assert response.status_code == 503
        assert 'synthetic' not in response.text
