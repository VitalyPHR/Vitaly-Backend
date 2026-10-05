import json
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    provider: str
    model: str
    key_env: str
    base_url: str


def routes():
    # Referencie nomes de variáveis, nunca coloque chaves no JSON de rotas.
    configured = json.loads(os.getenv("AI_ROUTES", "[]"))
    result = []
    for item in configured:
        route = Route(**item)
        if route.provider not in {"openai", "gemini"}:
            raise ValueError("Provider inválido")
        if not route.base_url.startswith("https://") or not route.model or not route.key_env:
            raise ValueError("Rota inválida")
        result.append(route)
    return result
