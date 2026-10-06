import json
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Route:
    provider: str
    model: str
    key_env: str
    base_url: str


def routes():
    """Configuração do operador; nunca recebe valores do frontend."""
    configured = json.loads(os.getenv("AI_ROUTES", "[]"))
    if not isinstance(configured, list) or len(configured) > 8:
        raise ValueError("AI_ROUTES deve ser uma lista de até 8 rotas")
    result = []
    identities = set()
    for item in configured:
        if not isinstance(item, dict) or set(item) != {"provider", "model", "key_env", "base_url"}:
            raise ValueError("Campos da rota inválidos")
        if any(not isinstance(value, str) or not value.strip() for value in item.values()):
            raise ValueError("Campos da rota devem ser textos preenchidos")
        route = Route(**item)
        if route.provider not in {"openai", "gemini"}:
            raise ValueError("Provider inválido")
        url = urlsplit(route.base_url)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("Use uma URL HTTPS sem credenciais, query ou fragmento")
        # A leitura de port rejeita valores não numéricos ou acima de 65535.
        if url.port == 0:
            raise ValueError("Porta da rota inválida")
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", route.key_env):
            raise ValueError("key_env deve ser o nome de uma variável de ambiente")
        identity = (route.provider, route.model, route.key_env, route.base_url.rstrip('/'))
        if identity in identities:
            raise ValueError("Rota duplicada")
        identities.add(identity)
        result.append(route)
    return result


def readiness():
    """Somente metadados: não retornar valores ou hashes de credenciais."""
    configured = routes()
    metadata = [{"provider": route.provider, "model": route.model,
                 "key_configured": bool(os.getenv(route.key_env, "").strip())}
                for route in configured]
    return {"ready_for_live": any(item["key_configured"] for item in metadata), "routes": metadata}
