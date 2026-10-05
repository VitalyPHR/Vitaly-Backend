# Configuração inicial do chat de IA

Fluxo: frontend → Django (JWT, perfil, consentimento, contexto) → FastAPI interno
(execução, Redis, clients, fallback) → provider. O modo padrão é `mock` e não exige
chaves externas. OCR permanece para uma etapa posterior.

## Arquivos e decisões

- `docker-compose.yml`: FastAPI sem porta publicada, sem Traefik e sem credenciais
  clínicas; apenas variáveis de execução. Django acessa `http://ia:8001`.
- `backend/apps/ai/urls.py` e `views/ai_assistant_chat_view.py`: contratos públicos.
- `models/ai_consent.py`: consentimento específico, sem reutilizar o aceite do login.
- `selectors/ai_assistant_chat_selector.py`: dono, vinculado ou cuidador ativo com
  visualização/gestão completa; vínculo excluído e apenas emergência não autorizam.
- `services/context_builder.py` e `context_sections/`: composição clínica extensível.
- `services/ai_assistant_chat_service.py`: lock, chamada interna, histórico, auditoria.
- `services/internal_client.py`: Bearer interno, timeout e validação de resposta.
- `ia/app/main.py`: autenticação interna, contratos, limite e concorrência.
- `ia/app/services/llm_service.py`: mock, orçamento total, cache e circuito por rota.
- `ia/app/services/clients/`: adapters dos dois protocolos HTTP.

O token interno foi gerado no `.env` local; ele não deve ser commitado. Em outra
instalação, copie `.env.example` e gere AI_INTERNAL_TOKEN com pelo menos 32 caracteres.
A variável precisa ser a mesma nos dois serviços.

## API pública

Todas as chamadas exigem `Authorization: Bearer <JWT do usuário>`.

1. Aceite específico: `POST /api/v1/ai/profiles/<profile_id>/consent/`

```json
{"granted": true, "terms_version": "ai-dev-v1"}
```

O frontend deve explicar o processamento e obter uma ação explícita antes de enviar
esse aceite. Para revogar, envie `granted: false` com a mesma versão. O texto de
consentimento desta versão destina-se ao ambiente de desenvolvimento fictício.

2. Nova conversa: `POST /api/v1/ai/profiles/<profile_id>/chat/`

```json
{"message": "Explique os dados fictícios do meu perfil."}
```

Resposta: `chat_id`, `request_id`, `answer`, `provider`, `model`, `simulated`, `cached`.
Para continuar, envie `message` e `chat_id`. O histórico é compartilhado por perfil;
um usuário autorizado ao perfil, com consentimento próprio, pode consultá-lo.

3. Histórico: `GET /api/v1/ai/profiles/<profile_id>/chats/<chat_id>/`.

Falhas de provider/Redis retornam 503 sem persistir mensagens parciais. Outra chamada
simultânea no perfil retorna 400. Sem consentimento: 403. Perfil inacessível: 404.
O modo mock identifica explicitamente a resposta como simulada.

## Validação local

```bash
docker compose build ia
docker compose up -d --no-deps backend ia
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test apps.ai
docker compose exec ia pytest -q
```

Health check interno autenticado, sem exibir o token:

```bash
docker compose exec backend python -c 'from django.conf import settings; from urllib.request import Request, urlopen; import django; django.setup(); r=Request("http://ia:8001/api/v1/ai/health", headers={"Authorization": "Bearer " + settings.AI_INTERNAL_TOKEN}); print(urlopen(r, timeout=5).read().decode())'
```

`docker compose port ia 8001` não deve apontar uma porta publicada. A rota pública
`/api/v1/ai/health` deixa de ser atendida pelo FastAPI. JWT e sessão Django continuam
no backend; a autenticação entre serviços é independente.

## Próxima etapa: chaves de API

No `.env`, preencha `OPENAI_API_KEY` e/ou `GEMINI_API_KEY`. Nunca envie as chaves em
conversa, payload do frontend ou commit. `AI_ROUTES` contém modelos e URLs de exemplo;
confirme os modelos liberados na sua conta. A ordem do JSON define o fallback.
Para outras chaves, adicione a variável explicitamente ao `environment` da IA no
Compose e referencie seu nome em `key_env`.

Depois mude `AI_MODE=live` e recrie os serviços:

```bash
docker compose up -d --no-deps backend ia
```

O modo live não chama mock quando faltam chaves; retorna 503. Valide cada rota com
mensagens fictícias antes de validar o fallback. Nenhum provider real foi exercitado
na configuração inicial. O módulo não faz diagnóstico ou prescrição.

Referências dos contratos HTTP:
- https://developers.openai.com/api/reference/resources/chat
- https://ai.google.dev/api/generate-content


## Resultado da validação inicial

Em 2026-10-05: 264 testes Django e 9 testes FastAPI passaram. Check Django e
verificação de migrações passaram. O teste real entre containers, em mock, exercitou
consentimento, chat, histórico e auditoria com dados fictícios revertidos.
O health check público retornou 404 e a porta 8001 não está publicada.
