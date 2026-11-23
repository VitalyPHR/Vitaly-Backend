# Revisao e continuidade do Vitaly — 2026-10-04

## Estado e escopo

Revisao das alteracoes locais da branch `feat/IA`, com base em
`7c7cbe0fcee216ebb8c428a09f6504baa2b2c992`, complementada por leitura
de autenticacao, modelos, configuracao, testes e rotas dos servicos.
Esta revisao nao certifica seguranca clinica ou prontidao para producao.

O usuario quer continuar manualmente, uma etapa por vez, entendendo
objetivo, motivo, arquivo, codigo, fluxo e validacao. Alteracoes futuras
precisam respeitar essa preferencia; esta revisao e publicacao foram
explicitamente autorizadas.

## Correcoes

- Chats e OCR registrados no Admin: apenas superusuarios ativos podem
  consultar; adicionar, alterar e excluir sao proibidos. Listagens
  carregam as relacoes exibidas com `select_related`.
- Login Google usa o resolvedor de apps do allauth, que aceita credenciais
  de ambiente ou um SocialApp vinculado ao site. Credenciais completas
  do ambiente tem prioridade; cadastros existentes sao preservados.
  Duplicidade entre apps elegiveis do banco retorna erro controlado.
- Contas inativas ou excluidas logicamente nao recebem JWT nem dispositivos.
- Excecoes do provider nao sao interpoladas nos logs de login social.
- Login nao inventa sexo ou data de nascimento: sem dados completos,
  nao cria um perfil clinico e retorna `user.profile_setup_required: true`.
  O frontend deve encaminhar esse usuario ao cadastro do perfil.
- Restauração de usuario corrigida com importacao do modelo Profile.
- Pacotes iniciais de IA e documentos de configuracao preparados.
- Exportacao repomix e cookies locais ficam fora do controle de versao.

## Arquitetura planejada, ainda nao implementada

Frontend → Django → FastAPI interno → providers.
Django controla autenticacao, autorizacao, consentimento, contexto,
historico e auditoria. FastAPI executa a IA. Redis suporta cache,
rate limit e circuit breaker. Chat inicialmente sincrono, sem vector DB
ou acesso do FastAPI ao banco clinico. Um client OpenAI-compatible e
outro Gemini; fallback por `(provider, model, key)`. OCR vem depois.

## Validacao

Antes das correcoes, 237 testes Django passaram. Depois das correcoes,
245 testes passaram. `manage.py check` nao encontrou problemas
(uma verificacao silenciada na configuracao existente) e
`manage.py makemigrations --check --dry-run` nao detectou alteracoes.
Testes de Google simulam a resposta remota;
o parsing, lookup e persistencia do allauth sao exercitados no teste
de credenciais por ambiente.

## Standards

Sem violacoes de padroes documentados identificadas nas alteracoes.
Corrigidos import ausente em restore, logs de excecoes do provider,
texto corrompido no Admin e teste que chamava outro teste diretamente.
Consentimento automatico, ausencia de CI e responsabilidade excessiva
da view permanecem limites conhecidos; nao foi feita refatoracao global.

## Spec

Scaffold e Admin implementam o escopo inicial. Login por ambiente foi
validado com allauth real e resposta HTTP simulada. A configuracao
de ambiente tem prioridade; duplicidade entre apps do banco e rejeitada
explicitamente, em vez de escolher um app arbitrario.
Restricoes de contas e dados ausentes ganharam regressao automatizada.
O modulo completo de IA e um trabalho futuro, descrito abaixo.

## Pendencias e limites

- Confirmar visualmente o Admin no navegador.
- Validar login real pelo frontend e configurar OAuth no Google Cloud.
- Substituir o segredo Google exposto na conversa. Nao armazenar segredos
  em documentos, fixtures, commits ou mensagens.
- O login social ainda registra consentimentos automaticamente; isso
  nao comprova aceite informado. Definir coleta explicita e consentimento
  para processamento externo antes de usar dados clinicos.
- Traefik ainda encaminha `/api/v1/ai` ao FastAPI, atualmente limitado
  a status/health. Isolar o servico antes de implementar chat/OCR.
- Historico JSONB nao constitui auditoria imutavel; leituras do Admin
  ainda nao geram auditoria especifica do modulo.
- `.github/workflow.yml` e um stub fora de `.github/workflows/`, sem jobs;
  nao existe CI funcional nesse arquivo. Planejar CI separadamente.
- Dependencias nao foram atualizadas ou auditadas contra vulnerabilidades.
- Desenvolver com dados sinteticos. Elegibilidade dos providers gratuitos
  para dados de saude depende de verificacao dos termos antes de uso.

## Proxima etapa

Concluir verificacao do Admin e planejar isolamento Django → FastAPI.
Depois definir contratos, fluxo com resposta simulada, contexto por
secoes, clients, fallback e controles de seguranca/concorrencia.


## Continuidade implementada — 2026-10-05

Autorizada a implementação da configuração inicial até a etapa das chaves.
FastAPI isolado do Traefik e sem porta publicada, sem credenciais do banco clínico.
Comunicação interna autenticada por token local, chat síncrono simulado, endpoints
Django de consentimento específico, chat e histórico, contexto por seções de
medicamentos/alergias, auditoria de operações da API, clients OpenAI-compatible e
Gemini, fallback por rota, cache, limites e circuito Redis implementados.

264 testes Django e 9 testes FastAPI passaram. Check Django passou e não há
migrações pendentes de geração. Migração de AiConsent aplicada ao banco local.
Smoke test real Django → FastAPI → Redis passou em mock com dados fictícios
revertidos; health público retornou 404 e porta 8001 não está publicada.

Próxima etapa: inserir chaves no .env, confirmar modelos disponíveis na conta,
ativar AI_MODE=live e validar providers com dados fictícios. OCR segue pendente.
Consultar docs/AI_SETUP.md e docs/adr/0001-ai-internal-chat.md para contratos,
fluxo, arquivos, validação e limites. Auditoria não é imutável, não cobre Admin
nem falhas. Nenhum provider externo foi exercitado com chave real.


## Continuidade — JWT/fingerprint e preparação de providers — 2026-10-06

Autorizada a implementação até precisar das chaves externas. Corrigidas edições
manuais das views/testes: views herdam IsAuthenticated + FingerprintPermission,
e testes utilizam JWTs assinados em cookies/header, sem autenticação forçada.
Novos logins por senha e social vinculam access/refresh ao fingerprint da sessão.
Refresh exige fingerprint do próprio token, usuário/dispositivo ativos e mantém
cookies Secure em HTTPS, HttpOnly e SameSite=Strict. Sessões antigas sem o claim no
refresh precisam de novo login.

Na IA, limite 429 do FastAPI é preservado pelo Django com Retry-After. Validação de
AI_ROUTES fortalecida e comando check_ai_setup implementado para diagnóstico sem
chamar providers nem exibir credenciais. Rotas OpenAI-compatible e Gemini estão
configuradas no ambiente local, mas ambas as chaves estão faltantes; modo continua mock.

Validação: 284 testes Django passaram com PostgreSQL real e cache de teste em memória
em um container temporário. 20 testes FastAPI passaram com transportes/Redis simulados.
Check Django passou. Teste integrado nos containers normais passou com login real,
fingerprint divergente negado, consentimento, refresh HTTPS, chamada real Django →
FastAPI → Redis em mock, histórico e auditoria; dados fictícios revertidos.

Comunicação do Compose estava bloqueada pelo firewall. A restauração da regra exata
br-64f675c11fcc / 172.18.0.0/16 foi inicialmente rejeitada pela revisão automática,
depois explicitamente autorizada pelo usuário e aplicada. Banco, Redis e IA voltaram
a responder. Não foram usados tokens reais de providers e nenhuma chamada externa
foi feita. Próxima etapa: inserir chaves no .env local, confirmar modelos na conta e
validar uma rota de cada vez em live. OCR e frontend continuam fora desta etapa.


## Revisão antes de commit/push — 2026-10-06

Refresh com claim fingerprint_hash ausente, não textual ou não ASCII retorna 401,
sem erro interno. Configuração de providers rejeita portas inválidas ou zero.
285 testes Django nos containers normais do Compose e 22 testes FastAPI passaram;
check Django, verificação de migrações e diagnóstico local de IA passaram.
AGENTS.md ganhou orientação para ajudar o usuário a obter APIs gratuitas com
consulta às condições oficiais, limites e proteção de credenciais.
