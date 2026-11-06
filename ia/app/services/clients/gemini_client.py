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
        if not isinstance(data, dict):
            raise ValueError("Resposta inválida")
        feedback = data.get("promptFeedback", {})
        if isinstance(feedback, dict) and feedback.get("blockReason"):
            raise ContentRejected()
        if not isinstance(data.get("candidates"), list) or not data["candidates"]:
            raise ValueError("Resposta inválida")
        candidate = data["candidates"][0]
        if not isinstance(candidate, dict):
            raise ValueError("Resposta inválida")
        if candidate.get("finishReason") in {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}:
            raise ContentRejected()
        if not isinstance(feedback, dict):
            raise ValueError("Resposta inválida")
        content = candidate.get("content")
        if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
            raise ValueError("Resposta inválida")
        texts = []
        for part in content["parts"]:
            if not isinstance(part, dict) or not isinstance(part.get("text", ""), str):
                raise ValueError("Resposta inválida")
            if not part.get("thought"):
                texts.append(part.get("text", ""))
        return "".join(texts)
