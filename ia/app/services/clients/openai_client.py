import httpx
from .errors import ContentRejected


async def generate(route, key, messages, system):
    async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
        response = await client.post(
            route.base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": route.model, "messages": [{"role": "system", "content": system}, *messages],
                  "max_tokens": 1024, "temperature": 0.2},
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("choices"), list) or not data["choices"]:
            raise ValueError("Resposta inválida")
        choice = data["choices"][0]
        if not isinstance(choice, dict):
            raise ValueError("Resposta inválida")
        if choice.get("finish_reason") == "content_filter":
            raise ContentRejected()
        message = choice.get("message")
        if not isinstance(message, dict):
            raise ValueError("Resposta inválida")
        if message.get("refusal"):
            raise ContentRejected()
        if not isinstance(message.get("content"), str):
            raise ValueError("Resposta inválida")
        return message["content"]
