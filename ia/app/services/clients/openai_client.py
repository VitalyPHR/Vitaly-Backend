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
        choice = response.json()["choices"][0]
        if choice.get("finish_reason") == "content_filter" or choice["message"].get("refusal"):
            raise ContentRejected()
        return choice["message"]["content"]
