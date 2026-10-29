# 💊 Arquitetura — Medicamentos e Interações Medicamentosas

> **Versão:** 1.0  
> **Data:** Setembro/2026  
> **Autor:** Equipe Vitaly — Backend  
> **Status:** ✅ Aprovado para implementação

---

## 1. Contexto e Motivação

O **Vitaly** precisa oferecer duas funcionalidades críticas para a gestão farmacológica do usuário:

1. **Listagem e busca de medicamentos** — para que o usuário cadastre um tratamento escolhendo o remédio de uma base confiável.
2. **Verificação automática de interações medicamentosas** — para alertar o usuário (e seus cuidadores) sempre que houver risco de combinação perigosa entre medicamentos ativos.

Essas funcionalidades não podem depender exclusivamente de APIs externas pagas (como a Interage), pois:

- O *free tier* é limitado (poucas requisições).
- Custos podem inviabilizar o TCC.
- Dependência externa cria risco de indisponibilidade.
- Dados sensíveis de prescrição sairiam do nosso servidor (impacto LGPD).

Por isso, adotamos uma **arquitetura em 3 camadas**, com dados locais e *fallback* externo opcional.

---

## 2. Visão Geral da Arquitetura

```text
┌─────────────────────────────────────────────────────────────────┐
│                     Frontend (React)                            │
│         Busca medicamento → Cadastra tratamento                 │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              Backend Django (Core Service)                      │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ CAMADA 1 — Catálogo de Medicamentos                       │  │
│  │ Fonte: ANVISA/CMED (dados abertos)                        │  │
│  │ Modelo: MedicationsCatalog                                │  │
│  │ ~43.000 medicamentos brasileiros                          │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ CAMADA 2 — Interações Locais                              │  │
│  │ Fonte: DDInter 2.0 (dataset acadêmico)                    │  │
│  │ Modelo: MedicationInteraction                             │  │
│  │ ~302.000 interações com severidade (GRAVE/MODERADA/LEVE)  │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ CAMADA 3 — Fallback Externo (opcional)                    │  │
│  │ Fonte: Detecta Interações (CRF-MG)                        │  │
│  │ Uso: apenas quando a Camada 2 não encontrar resultado     │  │
│  │ Cache: Redis 24h                                          │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Princípios

- **Local-first:** as camadas 1 e 2 rodam dentro do nosso servidor.
- **Fallback gracioso:** a camada 3 só é acionada se a 2 não cobrir.
- **Assíncrono:** a verificação de interações não bloqueia o cadastro de tratamento (roda via Celery).
- **Cacheado:** respostas do *fallback* são cacheadas por 24h no Redis.
- **Auditável:** toda consulta externa é registrada em `AccessAuditLog`.

---

## 3. Camada 1 — Catálogo de Medicamentos (ANVISA/CMED)

### 3.1 Fonte dos Dados

**ANVISA — Câmara de Regulação do Mercado de Medicamentos (CMED)**

- **URL:** <https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos>
- **Formato:** planilhas `.xlsx` atualizadas mensalmente
- **Licença:** dados abertos do governo federal

#### Campos relevantes

| Campo | Descrição |
|---|---|
| `REGISTRO` | Número de registro do produto na ANVISA |
| `PRODUTO` | Nome comercial |
| `SUBSTÂNCIA` | Princípio ativo |
| `LABORATÓRIO` | Fabricante |
| `APRESENTAÇÃO` | Forma farmacêutica |
| `CLASSE TERAPÊUTICA` | Categoria clínica |
| `TIPO DE PRODUTO (STATUS DO PRODUTO)` | Categoria regulatória |
| `TARJA` | Tipo de prescrição |

### 3.2 ETL

**Comando:**

```bash
python manage.py import_anvisa_catalog --file <caminho.xlsx>
```

**Comportamento:**

- Idempotente (pode rodar várias vezes).
- Deduplica por `anvisa_registration`.
- Ignora linhas sem registro ou sem nome.
- Normaliza tarjas (`- (*)` → `SEM_TARJA`).
- Mapeia tipo de produto via *substring matching*.

---

## 4. Camada 2 — Interações Locais (DDInter 2.0)

### 4.1 Fonte dos Dados

**DDInter 2.0 — Drug-Drug Interaction Database**

- **URL:** <http://ddinter.scbdd.com/>
- **Formato:** CSVs organizados por categoria ATC
- **Licença:** CC BY-NC-SA 4.0 (uso acadêmico)
- **Volume:** 2.290 medicamentos, 302.516 interações

### 4.2 Crosswalk EN → PT

O DDInter usa princípios ativos em inglês. O dicionário abaixo faz a tradução:

```text
apps/treatments/fixtures/ddi_to_pt.json
```

Detalhes em: [`MEDICATION_TRANSLATION.md`](./MEDICATION_TRANSLATION.md)

### 4.3 ETL

**Comando:**

```bash
python manage.py import_ddinter_interactions
```

**Comportamento:**

- Idempotente.
- Ordena pares por UUID (`A ↔ B == B ↔ A`).
- Mapeia severidade:
  - `Major` → `GRAVE`
  - `Moderate` → `MODERADA`
  - `Minor` → `LEVE`
- Ignora linhas sem tradução ou sem *match* no catálogo.

---

## 5. Camada 3 — Fallback Externo (Detecta Interações CRF-MG)

### 5.1 Por que ter fallback?

A Camada 2 cobre aproximadamente **302 mil interações**, mas pode falhar em casos como:

- Medicamentos muito novos.
- Princípios ativos com tradução ambígua.
- Combinações raras.

Nesses casos, acionamos o *fallback* externo — apenas para consulta pontual, **não para popular a base**.

### 5.2 Fonte

**Detecta Interações — CRF-MG**

- **URL:** <https://imses.crfmg.org.br/>
- **Formato:** REST/JSON
- **Licença:** gratuita
- **Cobertura:** ~330 interações graves validadas por especialistas

### 5.3 Configuração

No arquivo `.env`:

```env
CRF_MG_API_URL=https://imses.crfmg.org.br
CRF_MG_API_KEY=sua-chave
CRF_MG_TIMEOUT=5
CRF_MG_CACHE_TTL=86400
```

> [!NOTE]
> Se `CRF_MG_API_KEY` estiver vazia, o *fallback* é desabilitado automaticamente.

---

## 6. Fluxo Completo de Cadastro

```text
1. Frontend: usuário busca medicamento
   GET /api/medications/?search=ibuprofeno

2. Backend: consulta MedicationsCatalog (Camada 1)

3. Frontend: usuário escolhe e cadastra tratamento
   POST /api/treatments/

4. Backend (síncrono):
   - Cria Treatment
   - Gera schedules
   - Consulta Camada 2 (local)
   - Retorna 201 com alertas

5. Backend (assíncrono, Celery):
   - Consulta Camada 3 (fallback)
   - Cacheia no Redis
   - Registra em AccessAuditLog
   - Envia email se interação GRAVE
```

---

## 7. Cache e Performance

| Camada | Fonte | Latência esperada | Cache |
|---|---|---:|:---:|
| **1 — Catálogo** | PostgreSQL | ~5 ms | ❌ |
| **2 — Interações locais** | PostgreSQL | ~1 ms | ⚠️ Opcional |
| **3 — Fallback externo** | HTTP | ~500 ms–5 s | ✅ Redis 24h |

Detalhes em: [`performance.md`](./performance.md)

---

## 8. Auditoria e LGPD

Toda consulta à Camada 3 registra um log em `AccessAuditLog`:

```text
action        = CONSULTA_INTERACAO_EXTERNA
resource_type = MEDICATION_INTERACTION_FALLBACK
acting_user   = dono do perfil
resource_id   = id do tratamento
```

### Motivos

- **Transparência:** o titular pode consultar o histórico.
- **Rastreabilidade:** facilita a análise em caso de incidente.
- **Debug:** auxilia na investigação de integrações problemáticas.

> [!IMPORTANT]
> **O que sai do servidor:** apenas o princípio ativo. Nunca dados do paciente.

---

## 9. Manutenção

| Tarefa | Frequência | Responsável |
|---|---|---|
| Atualizar catálogo ANVISA | Trimestral | Backend |
| Atualizar dataset DDInter | Anual | Backend |
| Verificar disponibilidade CRF-MG | Mensal | DevOps |
| Revisar dicionário de tradução | Sob demanda | Backend |

---

## 10. Riscos e Mitigações

| Risco | Mitigação |
|---|---|
| DDInter não cobre medicamento novo | Fallback Camada 3 |
| CRF-MG fora do ar | Timeout + retorno vazio + log |
| Crosswalk DDInter ↔ ANVISA incompleto | Dicionário manual expansível |
| Dados da ANVISA desatualizados | Atualização trimestral |
| Consulta externa lenta bloqueia cadastro | Execução assíncrona (Celery) |
| LGPD: dados saem do servidor | Apenas princípio ativo é enviado |

---

## 11. Referências

- **ANVISA — CMED:** <https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos>
- **DDInter 2.0:** <http://ddinter.scbdd.com/>
- **Detecta Interações — CRF-MG:** <https://imses.crfmg.org.br/>
- **Licença CC BY-NC-SA 4.0:** <https://creativecommons.org/licenses/by-nc-sa/4.0/>

---

# 📘 Seção para o README

> A seção abaixo é uma versão resumida da arquitetura, pronta para ser adicionada ao `README.md` principal do projeto.

## 💊 Medicamentos e Interações

O **Vitaly** implementa verificação de interações medicamentosas em **3 camadas**, combinando dados locais (Brasil + internacional) e *fallback* externo opcional.

### 🗺️ Arquitetura em 3 camadas

```text
┌───────────────────────────────────────────────────────────────────┐
│                     POST /api/treatments/                         │
│                (cadastro de novo tratamento)                      │
└───────────────────────────┬───────────────────────────────────────┘
                            │
                            ▼
┌───────────────────────────────────────────────────────────────────┐
│  CAMADA 1 — Catálogo de Medicamentos                              │
│  Fonte: ANVISA/CMED (PMC)                                         │
│  Modelo: MedicationsCatalog (~43.000 medicamentos)                │
└───────────────────────────┬───────────────────────────────────────┘
                            │
                            ▼
┌───────────────────────────────────────────────────────────────────┐
│  CAMADA 2 — Interações Locais (síncrona)                          │
│  Fonte: DDInter 2.0 (dataset acadêmico)                           │
│  Modelo: MedicationInteraction (~302.000 interações)              │
│  → Retorna alertas no response do POST                            │
└───────────────────────────┬───────────────────────────────────────┘
                            │
               (o que não foi coberto localmente)
                            │
                            ▼
┌───────────────────────────────────────────────────────────────────┐
│  CAMADA 3 — Fallback Externo (assíncrona via Celery)              │
│  Fonte: CRF-MG (Detecta Interações)                               │
│  → Loga em AccessAuditLog (LGPD)                                  │
│  → Notifica por email se encontrar interação GRAVE                │
└───────────────────────────────────────────────────────────────────┘
```

### 📦 Camada 1 — Catálogo ANVISA/CMED

Contém os medicamentos registrados no Brasil (**nome comercial, princípio ativo, laboratório, apresentação, tarja e tipo regulatório**).

#### Como popular

1. Baixe a planilha PMC (Preço Máximo ao Consumidor) em:
   <https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos>
2. Salve em:

   ```text
   backend/data/raw/anvisa/anvisa_pmc_AAAA_MM.xlsx
   ```

3. Rode o ETL:

   ```bash
   docker compose exec backend python manage.py import_anvisa_catalog \
     --file /app/data/raw/anvisa/anvisa_pmc_2026_09.xlsx
   ```

#### Parâmetros

| Parâmetro | Obrigatório | Descrição |
|---|:---:|---|
| `--file` | ✅ | Caminho do arquivo `.xlsx` |
| `--dry-run` | ❌ | Simula a importação sem persistir os dados |

### 📦 Camada 2 — Interações DDInter 2.0

Dataset acadêmico com interações entre princípios ativos e severidade (`Major`, `Moderate` e `Minor`).

#### Como popular

1. Baixe os CSVs em: <http://ddinter.scbdd.com/>
2. Salve os arquivos em:

   ```text
   backend/data/raw/ddinter/*.csv
   ```

3. Rode o ETL:

   ```bash
   docker compose exec backend python manage.py import_ddinter_interactions
   ```

#### Parâmetros

| Parâmetro | Obrigatório | Descrição |
|---|:---:|---|
| `--dir` | ❌ | Diretório dos CSVs. Padrão: `data/raw/ddinter/` |
| `--translation` | ❌ | Dicionário EN → PT. Padrão: `apps/treatments/fixtures/ddi_to_pt.json` |
| `--dry-run` | ❌ | Simula a importação sem persistir os dados |

**Crosswalk EN → PT:** o arquivo `ddi_to_pt.json` mapeia princípios ativos do inglês (DDInter) para português (ANVISA). Detalhes em [`docs/MEDICATION_TRANSLATION.md`](./docs/MEDICATION_TRANSLATION.md).

### 📦 Camada 3 — Fallback CRF-MG

Serviço externo do **Conselho Regional de Farmácia de Minas Gerais** que cobre interações graves validadas por especialistas. É opcional — o sistema funciona sem ele.

#### Configuração

No `.env`:

```env
CRF_MG_API_URL=https://imses.crfmg.org.br
CRF_MG_API_KEY=sua-chave-obtida-com-o-crf-mg
CRF_MG_TIMEOUT=5
CRF_MG_CACHE_TTL=86400
```

> [!NOTE]
> Se a chave estiver vazia, o *fallback* é desabilitado automaticamente e o sistema continua funcionando apenas com as Camadas 1 e 2.

#### Comportamento

- Executa de forma assíncrona (**Celery**), fora do *request* HTTP.
- Cacheia respostas no **Redis por 24h**.
- Registra toda tentativa em `AccessAuditLog` (LGPD).
- Envia email ao dono do perfil se encontrar interação `GRAVE`.

### 🔧 Troubleshooting

| Sintoma | Causa provável | Solução |
|---|---|---|
| `Unknown command: 'import_anvisa_catalog'` | Arquivo não está em `management/commands/` | Verifique a estrutura da pasta |
| Colunas não encontradas na planilha | Nome da coluna diferente no mês atual | Ajuste `COLUMN_MAP` no comando |
| Tradução não encontrada | Caminho do dicionário errado | Use `--translation /app/apps/treatments/fixtures/ddi_to_pt.json` |
| Fallback desabilitado (URL ou API key ausente) | `CRF_MG_API_KEY` vazia no `.env` | Normal — sistema funciona sem ele |
| Timeout (5s) em Princípio A ↔ Princípio B | API do CRF-MG lenta ou fora do ar | Já tratado: retorna lista vazia e continua |
| `CommandError: Colunas obrigatórias não encontradas` | CSV do DDInter com formato diferente | Verifique a versão do dataset |
| Interações não aparecem no `POST /api/treatments/` | Camada 2 não populada | Rode `import_ddinter_interactions` |
