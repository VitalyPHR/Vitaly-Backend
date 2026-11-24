import asyncio
import hmac
import json
import os
from subprocess import SubprocessError
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from redis.asyncio import Redis
from redis.exceptions import RedisError
from app.models.chat import ChatRequest, ChatResponse
from app.services.llm_service import generate, ProviderUnavailable
from app.core.config import routes, readiness
from app.services.ocr_service import MAX_BYTES, InvalidOcrDocument, extract_text


@asynccontextmanager
async def lifespan(app):
    if len(os.getenv("AI_INTERNAL_TOKEN", "")) < 32:
        raise RuntimeError("Configure AI_INTERNAL_TOKEN com pelo menos 32 caracteres")
    if os.getenv("AI_MODE", "mock") not in {"mock", "live"}:
        raise RuntimeError("AI_MODE deve ser mock ou live")
    routes()  # Valida configuração antes de aceitar tráfego.
    app.state.redis = Redis.from_url(os.getenv("AI_REDIS_URL", "redis://redis:6379/2"),
                                    decode_responses=True, socket_timeout=3, socket_connect_timeout=3)
    app.state.slots = asyncio.Semaphore(4)
    app.state.ocr_slots = asyncio.Semaphore(2)
    yield
    await app.state.redis.aclose()


app = FastAPI(title="Vitaly AI interno", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def authenticate(authorization: str = Header(default="")):
    expected = os.getenv("AI_INTERNAL_TOKEN", "")
    if len(expected) < 32 or not hmac.compare_digest(authorization, "Bearer " + expected):
        raise HTTPException(401, "Credencial interna inválida")


@app.get("/api/v1/ai/health", dependencies=[Depends(authenticate)])
async def health():
    try:
        await app.state.redis.ping()
    except RedisError:
        raise HTTPException(503, "Redis indisponível") from None
    return {"status": "healthy", "mode": os.getenv("AI_MODE", "mock"), **readiness()}


@app.post("/internal/ocr", dependencies=[Depends(authenticate)])
async def ocr(request: Request):
    try:
        await asyncio.wait_for(app.state.ocr_slots.acquire(), timeout=1)
    except asyncio.TimeoutError:
        raise HTTPException(503, "Serviço ocupado") from None
    try:
        data = bytearray()
        async with asyncio.timeout(2):
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Arquivo acima de 8 MB")
                data.extend(chunk)
        text = await asyncio.to_thread(extract_text, bytes(data))
        return {"text": text}
    except InvalidOcrDocument as error:
        raise HTTPException(422, str(error)) from None
    except (OSError, SubprocessError, TimeoutError):
        raise HTTPException(503, "Extração temporariamente indisponível") from None
    finally:
        app.state.ocr_slots.release()


@app.post("/internal/chat", response_model=ChatResponse, dependencies=[Depends(authenticate)])
async def chat(payload: ChatRequest):
    if len(json.dumps(payload.context)) > 16000 or payload.messages[-1].role != "user":
        raise HTTPException(422, "Contexto ou sequência inválidos")
    redis = app.state.redis
    try:
        # INCR + EXPIRE na mesma execução: contador não pode ficar sem expiração.
        count = await redis.eval("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n", 1,
                                 "ai:rate:" + str(payload.scope))
        if count > 30:
            raise HTTPException(429, "Limite de solicitações atingido")
        try:
            await asyncio.wait_for(app.state.slots.acquire(), timeout=1)
        except asyncio.TimeoutError:
            raise HTTPException(503, "Serviço ocupado") from None
        try:
            return await generate(payload, redis)
        finally:
            app.state.slots.release()
    except RedisError:
        raise HTTPException(503, "Controles de execução indisponíveis") from None
    except ProviderUnavailable:
        raise HTTPException(503, "Nenhuma rota de IA disponível") from None
