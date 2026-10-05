from urllib.parse import quote
import httpx
from .errors import ContentRejected


async def generate(route, key, messages, system):
    # Gemini chama a fala do assistente de "model".
    contents = [{"role": "model" if m["role"] == "assistant" else "user",
                 "parts": [{"text": m["content"]}]} for m in messages]
    async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
        response = await client.post(
            route.base_url.rstrip("/") + "/models/" + quote(route.model, safe="") + ":generateContent",
            headers={"x-goog-api-key": key},
            json={"contents": contents, "systemInstruction": {"parts": [{"text": system}]},
                  "generationConfig": {"maxOutputTokens": 1024, "temperature": 0.2}},
        )
        response.raise_for_status()
        data = response.json()
        if data.get("promptFeedback", {}).get("blockReason"):
            raise ContentRejected()
        candidate = data["candidates"][0]
        if candidate.get("finishReason") in {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}:
            raise ContentRejected()
        parts = candidate["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
