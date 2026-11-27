# Configuração inicial do chat de IA

Para entender a arquitetura, o fluxo completo, as rotas e a revisão do Swagger,
leia o [guia do módulo de IA](AI_MODULE_GUIDE.md). As próximas etapas estão no
[plano de melhorias do assistente](AI_IMPROVEMENT_PLAN.md).

Fluxo: frontend → Django (JWT, perfil, consentimento, contexto) → FastAPI interno
(execução, Redis, clients, fallback) → provider. O modo padrão é `mock` e não exige
chaves externas. OCR de receitas roda localmente no mesmo serviço interno.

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

Todas as chamadas exigem JWT válido (cookie `vitaly_access` ou header
`Authorization: Bearer <JWT do usuário>`) e cookie `vitaly_fingerprint` cujo SHA-256
corresponda ao claim `fingerprint_hash` do token. As views herdam as permissões
globais IsAuthenticated + FingerprintPermission. Ter fingerprint não substitui
acesso ao perfil ou consentimento.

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

O chat recebe somente alergias e tratamentos ativos do perfil; diagnósticos clínicos
não integram o contexto. Perguntas sobre os próprios diagnósticos recebem uma resposta
de escopo, sem inferi-los a partir de medicamentos ou alergias. A pesquisa externa não
está disponível. Mensagens de pesquisas antigas que já estejam salvas no histórico
não são enviadas ao modelo em conversas de perfil.

Falhas de provider/Redis retornam 503 sem persistir mensagens parciais. Limite de
requisições retorna 429 também no Django, com Retry-After de 60 segundos. Outra chamada
simultânea no perfil retorna 400. Sem consentimento: 403. Perfil inacessível: 404.
O modo mock identifica explicitamente a resposta como simulada.

## Validação local

### Testar pelo Swagger do Django

Abra `/api/docs/swagger/` no endereço do backend (por exemplo,
`https://localhost/api/docs/swagger/`, se o Compose local estiver configurado).
As três operações ficam no grupo **IA**, com campos e exemplos de entrada.
O FastAPI permanece interno; não é necessário publicar sua porta ou seu Swagger.

1. Execute `POST /api/auth/login/` usando **Try it out**, com uma conta de teste
   fictícia existente. O navegador recebe os cookies de JWT e fingerprint.
   Faça todas as chamadas no mesmo endereço e navegador. Se os cookies forem
   Secure, mantenha HTTPS. Não é necessário copiar tokens para **Authorize**.
2. Obtenha o UUID de um perfil fictício acessível ao usuário pela API de perfis.
   Esse UUID é o `profile_id`, não o ID do usuário.
3. Em **IA**, execute o consentimento com esse `profile_id`, `granted: true` e
   `terms_version: "ai-dev-v1"` (ou a versão definida em `AI_CONSENT_VERSION`).
   Espere HTTP 200.
4. Execute o chat com `{"message": "Explique os dados fictícios do meu perfil."}`.
   Para iniciar uma conversa, omita `chat_id`. Espere HTTP 200; em mock,
   `simulated` deve ser `true`.
5. Copie o `chat_id` retornado e envie outra mensagem com esse UUID para continuar.
   Consulte o histórico preenchendo `profile_id` e `chat_id`; espere os pares
   de mensagens do usuário e assistente.
6. Revogue o consentimento com `granted: false`. Uma nova mensagem deve retornar
   HTTP 403. Conceda novamente para continuar os testes.

HTTP 401 indica problema com JWT; HTTP 403 pode indicar fingerprint inválido ou
falta de consentimento; HTTP 404 indica perfil/conversa inacessível ou inexistente.
HTTP 503 exige verificar `check_ai_setup` antes de tentar novamente.

Chaves de provedores e `AI_INTERNAL_TOKEN` ficam apenas no `.env` local, fora de
commits. Não devem ser preenchidos no Swagger público. O modo live é configurado
no serviço, não no corpo da mensagem. `simulated: false` confirma uma execução
real; o modo mock não comprova a validade da chave.

### OCR de receitas

Reconstrua a imagem de `ia` com `docker compose build ia` para incluir Tesseract
em português e Poppler. O OCR funciona em qualquer modo do chat e não envia
arquivos a provedores externos. Pela tela Documentos, envie uma receita de
exemplo e abra **Digitalizar receita** nos detalhes. São aceitos JPG, PNG,
WEBP e PDFs de até três páginas, com até 8 MB para extração.

O Django lê o arquivo do storage, chama o FastAPI interno e cria um resultado
pendente. A tela mostra o texto extraído e permite corrigir medicamento,
posologia ou data antes de aprovar, ou rejeitar a extração. A aprovação
salva a revisão e não altera a receita original nem cria tratamentos.
Campos sugeridos podem vir em branco. A cobertura de manuscritos e a meta
de acurácia do SRS dependem de uma validação com amostra representativa.

A API usa `GET`, `POST` e `PATCH` em
`/api/v1/ai/documents/<document_id>/ocr/`. A leitura e a escrita respeitam
as permissões do perfil. O `PATCH` exige o identificador do resultado revisado.

### Chat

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


## JWT/fingerprint e diagnóstico de configuração — 2026-10-06

Access e refresh de novos logins (senha e social) recebem o mesmo fingerprint_hash.
A renovação exige que o fingerprint do cookie pertença ao refresh recebido e que
o usuário e o dispositivo estejam ativos. Cookies renovados mantêm Secure em HTTPS,
HttpOnly e SameSite=Strict. Sessões antigas cujo refresh não tenha esse claim precisam
fazer login novamente. Cookies válidos mais JWT não comprovam identidade física do
dispositivo; a verificação vincula as credenciais da sessão.

Testes de API usam JWT assinado em cookie/header. Há testes de login e refresh reais
no Django, incluindo rotação, rejeição de outra sessão, token expirado/inválido,
usuário inativo/excluído e dispositivo revogado. Providers sociais continuam simulados.

Diagnóstico sem consumir provider nem imprimir credenciais:

```bash
docker compose exec backend python manage.py check_ai_setup
```

O comando verifica health autenticado/Redis, mostra modo, provider, modelo e apenas
se a chave está configurada. Presença não comprova validade da chave ou disponibilidade
do modelo. Configure primeiro uma rota e chave, confirme o modelo na conta e só então
ative live para validar com uma mensagem fictícia.

AI_ROUTES aceita até oito rotas distintas, com campos de texto, nome de variável em
key_env e URL HTTPS sem credenciais/query/fragmento. Fallback continua na ordem da lista.


Validação dessa etapa: 284 testes Django com PostgreSQL real e cache de teste em
memória; 20 testes FastAPI com providers/Redis simulados. O fluxo integrado nos
containers normais passou em mock usando login real, renovação HTTPS, consentimento,
chat, histórico e auditoria. Dados fictícios do banco foram revertidos. As chaves de
OpenAI-compatible e Gemini ainda estão ausentes; nenhum provider real foi chamado.


Revisão antes da publicação, em 2026-10-06: 285 testes Django executados nos containers
normais do Compose e 22 testes FastAPI passaram. Check Django e verificação de
migrações passaram. Acrescentadas regressões para refresh com claim ausente ou
malformado e portas inválidas na configuração de providers. Diagnóstico local
confirmou modo mock, Redis saudável e chaves externas ausentes.
