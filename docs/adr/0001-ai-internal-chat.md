# ADR 0001 — Chat síncrono e serviço de IA interno

Data: 2026-10-05. Estado: aceito para desenvolvimento com dados fictícios.

Django é o único ponto de entrada público de IA. Controla JWT, acesso ao perfil,
consentimento explícito por usuário/perfil, contexto, histórico e auditoria.
FastAPI não recebe credenciais do banco clínico e não é publicado pelo Traefik.
Django chama o serviço usando um token interno aleatório e timeout de 45 segundos.
O token interno não é uma chave de provedor.

O chat é síncrono. Um lock Redis por perfil serializa mensagens, com TTL de 60s.
Não se mantém transação de banco durante a chamada HTTP. Consentimento e acesso
são revalidados antes de persistir o par mensagem/resposta. O histórico é limitado
a 200 mensagens; enviam-se até 20 mensagens anteriores e contexto de até 15KB.
Medicamentos ativos e alergias são seções extensíveis; dados identificadores não
são incluídos automaticamente. Campos de texto livre e a mensagem podem conter
identificadores se o usuário os digitar: usar apenas dados inteiramente fictícios.

FastAPI tem modo mock padrão e live explícito. Clients HTTP distintos atendem
Chat Completions OpenAI-compatible e generateContent Gemini. Fallback segue a
ordem de AI_ROUTES; chaves ausentes são ignoradas. Não há fallback silencioso para
mock no modo live. Falhas transitórias/401 abrem um circuito de 60s por rota.
Rejeições 400/403 e rejeições explícitas de segurança não reenviam conteúdo a
outro provider. Respostas malformadas podem acionar fallback. Cache Redis dura 120s e inclui perfil, mensagens, contexto,
configuração de rotas, impressão das chaves e versão do prompt na identidade.
Limite de 30 requisições/minuto por perfil e 4 execuções simultâneas por processo.
Redis indisponível impede execução. Orçamento total dos providers: 40 segundos.

Auditoria usa AccessAuditLog para consentimento, mensagens concluídas e consultas
ao histórico pela API. Não armazena conteúdo nem chaves nesses eventos. A auditoria
existente não é imutável e não cobre consultas pelo Admin ou chamadas que falharam.

Sem vector DB, OCR ou acesso direto do FastAPI ao banco clínico nesta etapa.
As validações usam dados fictícios e providers HTTP simulados; validação real dos
providers depende de chaves válidas e modelos disponíveis na conta.


## Complemento — 2026-10-06

Views de IA herdam autenticação JWT e FingerprintPermission globais. Novos logins
vinculam access e refresh ao mesmo fingerprint_hash, inclusive login social.
Refresh exige correspondência desse claim ao cookie e conta/dispositivo ativos.
Sessões anteriores sem o claim no refresh precisam fazer novo login.

Limite de execução 429 do FastAPI é preservado pelo client e devolvido pelo Django.
Health autenticado e comando check_ai_setup informam somente metadados de configuração;
não mostram chaves e não validam disponibilidade real de providers. Configuração de
rotas rejeita duplicatas, campos inválidos e URLs contendo credenciais.
