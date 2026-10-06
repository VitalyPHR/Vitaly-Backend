import json
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from django.conf import settings


class AiUnavailable(Exception):
    pass


class AiRateLimited(AiUnavailable):
    pass


def generate(payload):
    token = settings.AI_INTERNAL_TOKEN
    if len(token) < 32:
        raise AiUnavailable()
    request = Request(settings.AI_SERVICE_URL.rstrip('/') + '/internal/chat',
                      data=json.dumps(payload).encode(), method='POST',
                      headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token})
    try:
        with urlopen(request, timeout=45) as response:
            result = json.loads(response.read(40000))
        if (not isinstance(result, dict) or result.get('request_id') != payload['request_id'] or
                not isinstance(result.get('answer'), str) or not 0 < len(result['answer']) <= 8000 or
                not isinstance(result.get('simulated'), bool) or
                not isinstance(result.get('provider'), str) or not isinstance(result.get('model'), str)):
            raise ValueError('Contrato inválido')
        return result
    except HTTPError as error:
        if error.code == 429:
            raise AiRateLimited() from None
        raise AiUnavailable() from None
    except (URLError, TimeoutError, ValueError, OSError):
        # Não devolver corpo remoto, contexto ou credenciais ao usuário/log.
        raise AiUnavailable() from None
