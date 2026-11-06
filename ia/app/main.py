import asyncio
import hmac
import json
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Header, HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError
from app.models.chat import ChatRequest, ChatResponse
from app.services.llm_service import generate, ProviderUnavailable
from app.core.config import routes, readiness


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
