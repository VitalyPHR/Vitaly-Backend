# Compartilhamento de Saúde — Shared Links

O Vitaly permite que o titular de um perfil **compartilhe informações
de saúde com terceiros** (médicos, familiares, socorristas) por meio de
**links temporários e revogáveis**, acessíveis **sem login**.

Este módulo é a base de segurança para casos onde o acesso pontual a
dados clínicos precisa acontecer fora do fluxo normal de autenticação —
como em uma emergência real ou ao enviar um exame para um médico.

---

## 🎯 Visão geral

| Aspecto | Detalhe |
| :--- | :--- |
| **App Django** | `apps.sharing` |
| **Modelos principais** | `SharedLink`, `AccessAuditLog` |
| **Token** | URL-safe, 24 bytes (192 bits), gerado por `secrets.token_urlsafe` |
| **Expiração** | Obrigatória, máximo 30 dias |
| **Limite de views** | Opcional (`max_views`), controlado atomicamente |
| **Revogação** | Manual e imediata pelo dono |
| **Auditoria** | 100% das ações registradas em `AccessAuditLog` |

---

## 📋 Regras de negócio

| Regra | Descrição |
| :--- | :--- |
| **Escopos disponíveis** | `PERFIL_EMERGENCIA`, `DOCUMENTO_UNICO`, `PRONTUARIO_COMPLETO` |
| **Expiração** | Deve ser futura e no máximo 30 dias à frente |
| **`resource_id`** | Obrigatório apenas quando `scope = DOCUMENTO_UNICO` |
| **Proibido** | `resource_id` em escopos diferentes de `DOCUMENTO_UNICO` |
| **`max_views`** | Opcional. Quando atingido, o link retorna 410 |
| **Revogação** | Não pode ser aplicada duas vezes (segunda tentativa → 400) |
| **RN02** | Escopo de emergência **não** expõe exames, receitas ou metadados internos |
| **Auditoria** | Toda tentativa de acesso é registrada (mesmo as que falham por expiração/revogação) |

---

## 🔐 Permissões

### Quem **pode** criar/listar/revogar links

- ✅ O **dono** do perfil (`owner_user`)
- ✅ **Cuidador ativo** com permissão `GESTAO_COMPLETA`
- ✅ Usuário **linked_user** (dependente com conta própria)

### Quem **não pode**

- ❌ Cuidador com `VISUALIZACAO` (apenas leitura)
- ❌ Cuidador com `APENAS_EMERGENCIA`
- ❌ Terceiros sem conta (esses apenas **consomem**)

### Acesso público (sem login)

Qualquer pessoa com o **token válido** acessa o recurso compartilhado.
Não há autenticação, mas as validações de expiração/revogação/views
são aplicadas a cada requisição.

---

## 🗺️ Fluxo completo

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. Dono cria link         POST /api/shared-links/               │
│    Payload: { profile_id, scope, expires_at, max_views? }      │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. Backend gera token e persiste SharedLink                     │
│    - access_token = secrets.token_urlsafe(24)                   │
│    - Registra em AccessAuditLog (COMPARTILHAMENTO)              │
│    - Retorna share_url                                          │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. Dono compartilha URL com terceiro                            │
│    https://vitaly.com/shared/<token>                            │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4. Terceiro acessa         GET /api/public/shared/<token>/      │
│    - Sem autenticação                                           │
│    - Backend valida: expiração, revogação, max_views            │
│    - Consome view_count atomicamente                            │
│    - Registra em AccessAuditLog (VISUALIZACAO)                  │
│    - Retorna { link, data } conforme o escopo                   │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. Dono revoga (opcional)   POST /api/shared-links/<id>/revoke/ │
│    - revoked_at = now                                           │
│    - Registra em AccessAuditLog (EDICAO)                        │
│    - Próximos acessos → 410 Gone                                │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📡 Endpoints

### Autenticados (dono / cuidador com gestão)

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `POST` | `/api/shared-links/` | Cria um link |
| `GET` | `/api/shared-links/?profile_id=<uuid>` | Lista links de um perfil |
| `GET` | `/api/shared-links/?profile_id=<uuid>&active_only=false` | Inclui expirados/revogados |
| `GET` | `/api/shared-links/<id>/` | Detalhe de um link |
| `POST` | `/api/shared-links/<id>/revoke/` | Revoga o link |

### Público (sem login)

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `GET` | `/api/public/shared/<token>/` | Acessa o recurso compartilhado |

### Auditoria (LGPD)

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `GET` | `/api/audit-logs/?profile_id=<uuid>` | Histórico de acessos |
| `GET` | `/api/audit-logs/?action=VISUALIZACAO` | Filtro por tipo |
| `GET` | `/api/audit-logs/?from_date=2026-01-01&to_date=2026-12-31` | Filtro por período |
| `GET` | `/api/audit-logs/<id>/` | Detalhe de um log |

---

## 🧪 Exemplos de uso

### 1. Criar link de emergência (24h, 10 acessos)

```http
POST /api/shared-links/
Authorization: (cookie de sessão)
Content-Type: application/json

{
  "profile_id": "123e4567-e89b-12d3-a456-426614174000",
  "scope": "PERFIL_EMERGENCIA",
  "expires_at": "2026-10-10T23:59:59Z",
  "max_views": 10
}
```

**Resposta 201 Created:**

```json
{
  "id": "a1b2c3d4-...",
  "profile": "123e4567-...",
  "created_by_user": "9f8e7d6c-...",
  "created_by_email": "joao@vitaly.com",
  "scope": "PERFIL_EMERGENCIA",
  "resource_id": null,
  "access_token": "xK9m2pQ...",
  "share_url": "https://vitaly.com/shared/xK9m2pQ...",
  "expires_at": "2026-10-10T23:59:59Z",
  "max_views": 10,
  "view_count": 0,
  "revoked_at": null,
  "created_at": "2026-10-09T14:30:00Z",
  "is_expired": false,
  "is_revoked": false,
  "is_view_limit_reached": false,
  "is_active": true
}
```

### 2. Criar link de documento único

```http
POST /api/shared-links/

{
  "profile_id": "123e4567-...",
  "scope": "DOCUMENTO_UNICO",
  "resource_id": "d4e5f6a7-...",
  "expires_at": "2026-10-15T23:59:59Z"
}
```

### 3. Acessar publicamente (sem auth)

```http
GET /api/public/shared/xK9m2pQ.../
```

**Resposta 200 (escopo emergência):**

```json
{
  "link": {
    "scope": "PERFIL_EMERGENCIA",
    "expires_at": "2026-10-10T23:59:59Z",
    "views_remaining": 9
  },
  "data": {
    "profile_name": "João Silva",
    "blood_type": "O+",
    "weight_kg": "78.50",
    "is_organ_donor": true,
    "allergies_list": "Dipirona, Amendoim",
    "continuous_medications": "Losartana 50mg",
    "chronic_conditions_list": "Hipertensão",
    "surgical_history": null,
    "additional_notes": null,
    "last_updated_at": "2026-10-09T14:00:00Z",
    "contacts": [
      {
        "id": "c1...",
        "profile": "123e4567-...",
        "contact_name": "Maria Silva",
        "phone_number": "+5511999999999",
        "phone_secondary": null,
        "relationship": "Mãe",
        "priority_order": 1,
        "created_at": "...",
        "updated_at": "..."
      }
    ]
  }
}
```

**Resposta 200 (escopo documento):**

```json
{
  "link": {
    "scope": "DOCUMENTO_UNICO",
    "expires_at": "2026-10-15T23:59:59Z",
    "views_remaining": null
  },
  "data": {
    "id": "d4e5f6a7-...",
    "title": "Hemograma Completo",
    "document_type": "EXAME_LABORATORIAL",
    "document_date": "2026-10-01",
    "issuing_doctor_name": "Dra. Carla",
    "issuing_institution": "Laboratório Central",
    "storage_url": "https://minio:9000/...?X-Amz-Expires=3600&...",
    "uploaded_at": "2026-10-02T10:15:00Z"
  }
}
```

**Resposta 200 (escopo prontuário):**

```json
{
  "link": { "scope": "PRONTUARIO_COMPLETO", ... },
  "data": {
    "patient": {
      "full_name": "João Silva",
      "gender_biologic": "M",
      "date_of_birth": "1990-01-01"
    },
    "emergency_profile": { ... },
    "allergies": [ ... ],
    "active_treatments": [ ... ],
    "recent_vaccines": [ ... ],
    "recent_lab_results": [ ... ],
    "recent_documents": [ ... ],
    "generated_at": "2026-10-09T14:32:11Z"
  }
}
```

### 4. Revogar link

```http
POST /api/shared-links/a1b2c3d4-.../revoke/
Authorization: (cookie de sessão)
```

**Resposta 200:**

```json
{
  "id": "a1b2c3d4-...",
  "is_active": false,
  "is_revoked": true,
  "revoked_at": "2026-10-09T15:00:00Z",
  ...
}
```

### 5. Listar auditoria

```http
GET /api/audit-logs/?profile_id=123e4567-...
Authorization: (cookie de sessão)
```

**Resposta 200 (paginada):**

```json
{
  "count": 5,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "...",
      "acting_user": null,
      "acting_user_email": null,
      "profile": "123e4567-...",
      "profile_name": "João Silva",
      "action": "VISUALIZACAO",
      "action_display": "Visualização",
      "resource_type": "PERFIL_EMERGENCIA",
      "resource_id": "a1b2c3d4-...",
      "ip_address": "200.100.50.25",
      "created_at": "2026-10-09T14:32:11Z"
    },
    {
      "id": "...",
      "action": "COMPARTILHAMENTO",
      "action_display": "Compartilhamento",
      "resource_type": "SharedLink",
      "resource_id": "a1b2c3d4-...",
      "ip_address": "200.100.50.25",
      "created_at": "2026-10-09T14:30:00Z"
    }
  ]
}
```

---

## 📊 Códigos de status

| Código | Quando acontece |
| :--- | :--- |
| `200 OK` | Requisição bem-sucedida |
| `201 Created` | Link criado com sucesso |
| `204 No Content` | (Não usado neste módulo) |
| `400 Bad Request` | Payload inválido: expiração no passado, `resource_id` faltando, `max_views=0` |
| `401 Unauthorized` | Requisição autenticada sem credenciais |
| `403 Forbidden` | Usuário autenticado sem permissão (ex: cuidador VIEW_ONLY criando link) |
| `404 Not Found` | Token inexistente ou link deletado |
| `410 Gone` | Link expirado, revogado, com `max_views` esgotado ou documento deletado |

---

## 🔒 Segurança e LGPD

### Segurança do token

- **192 bits de entropia** (`secrets.token_urlsafe(24)`) — inviável de adivinhar
- **Único por definição** — constraint `UNIQUE` no banco
- **Sem senha** — o token por si só é a credencial (design consciente)
- **HTTPS obrigatório em produção** — configurar `secure=True` no cookie via `SHARING_BASE_URL` + Traefik

### Privacidade (RN02)

O escopo `PERFIL_EMERGENCIA` expõe **apenas**:

| Campo | Exposto? |
| :--- | :--- |
| Tipo sanguíneo | ✅ |
| Peso | ✅ |
| É doador de órgãos | ✅ |
| Alergias | ✅ |
| Medicamentos contínuos | ✅ |
| Doenças crônicas | ✅ |
| Histórico cirúrgico | ✅ |
| Contatos de emergência | ✅ |
| ID do perfil | ❌ |
| Documentos / exames | ❌ |
| Receitas | ❌ |
| Notas administrativas | ❌ |

### Auditoria (LGPD art. 18)

- **Toda ação é registrada** em `AccessAuditLog` com `ip_address`, `created_at`, `acting_user`, `action`, `resource_type`, `resource_id`
- O titular pode consultar o histórico completo via `/api/audit-logs/`
- Apenas o próprio titular (ou `linked_user`) acessa seus logs
- Logs sem `profile` (ex: LOGIN) ficam restritos ao `acting_user` ou staff

### Consentimento explícito

O compartilhamento só é criado por decisão do titular. Não há geração
automática de links em nenhum fluxo.

---

## 🧪 Testes

### Rodar todos os testes do módulo

```bash
python manage.py test apps.sharing.tests
```

### Rodar apenas os testes end-to-end

```bash
python manage.py test apps.sharing.tests.test_e2e
```

### Rodar um cenário específico

```bash
python manage.py test apps.sharing.tests.test_e2e.SharedLinkE2ETest.test_full_flow_with_revocation
```

### Cenários cobertos pelos testes E2E

| Teste | O que valida |
| :--- | :--- |
| `test_full_flow_emergency_scope` | Criar → acessar → auditar (emergência) |
| `test_full_flow_document_scope` | Criar → acessar (documento + URL assinada) |
| `test_max_views_exhaustion` | Bloqueio na 3ª leitura com `max_views=2` |
| `test_expired_link_returns_410` | Expiração não consome `view_count` |
| `test_full_flow_with_revocation` | Revogação bloqueia acesso posterior |
| `test_audit_logs_listing_after_access` | Histórico acessível pelo dono |
| `test_other_user_cannot_see_links` | Isolamento entre usuários |
| `test_caregiver_with_gestao_can_create_link` | Cuidador com `GESTAO_COMPLETA` cria |
| `test_caregiver_view_only_cannot_create_link` | Cuidador com `VISUALIZACAO` não cria |
| `test_emergency_scope_only_returns_critical_data` | RN02 |

---

## 🛠️ Configuração

### Variável de ambiente

O backend usa `SHARING_BASE_URL` para montar o `share_url` retornado
ao frontend. Ele deve apontar para a **rota pública do frontend**
(não a API).

**`.env` do backend:**

```env
# URL do frontend que renderiza a página de link compartilhado
SHARING_BASE_URL=https://vitaly.com
```

**Resultado:** `share_url` = `https://vitaly.com/shared/<token>`

### Rota do frontend

O frontend deve ter uma página em `/shared/:token` que consome
`/api/public/shared/<token>/` e renderiza o conteúdo conforme o escopo.

Sugestão de estrutura:

```
src/features/shared/
├── pages/
│   └── SharedResourcePage.tsx
├── components/
│   ├── EmergencyScopeView.tsx      # Bloco de emergência
│   ├── DocumentScopeView.tsx       # Bloco de documento
│   └── FullRecordScopeView.tsx     # Bloco de prontuário
└── services/
    └── sharedResourceService.ts
```

---

## 🗄️ Modelos

### `SharedLink`

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | UUID | PK |
| `profile` | FK → `Profile` | Perfil dono do conteúdo |
| `created_by_user` | FK → `User` | Quem criou o link |
| `scope` | CharField | `PERFIL_EMERGENCIA` / `DOCUMENTO_UNICO` / `PRONTUARIO_COMPLETO` |
| `resource_id` | UUID (opcional) | Documento, quando `scope = DOCUMENTO_UNICO` |
| `access_token` | CharField (unique) | Token URL-safe |
| `expires_at` | DateTime | Expiração |
| `max_views` | Integer (opcional) | Limite de acessos |
| `view_count` | Integer | Contador atual |
| `revoked_at` | DateTime (opcional) | Revogação manual |
| `created_at` | DateTime | Criação |

### `AccessAuditLog`

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | UUID | PK |
| `acting_user` | FK → `User` (nullable) | Quem agiu (NULL em acesso público) |
| `profile` | FK → `Profile` (nullable) | Perfil alvo |
| `action` | CharField | `VISUALIZACAO`, `CRIACAO`, `EDICAO`, `COMPARTILHAMENTO`, `LOGIN`, `LOGOUT` |
| `resource_type` | CharField | Tipo do recurso (ex: `SharedLink`, `MedicalDocument`) |
| `resource_id` | UUID (opcional) | ID do recurso |
| `ip_address` | CharField | IP do cliente |
| `created_at` | DateTime | Timestamp |

---

## 📌 Limitações conhecidas

- Sem senha adicional no link (apenas o token). Suficiente para o MVP.
- Sem notificação automática ao dono quando um link é acessado (v2).
- `PRONTUARIO_COMPLETO` retorna um **resumo estruturado**, não um dump
  completo — evita payloads gigantes e mantém a performance.
- Não há suporte a "edição" do link após criação. Se o dono quiser outro
  comportamento, cria um novo e revoga o antigo.

---

## 🚀 Melhorias futuras

- **Senha opcional** no link (`password_hash`)
- **Notificação push** ao dono em cada acesso
- **Marcação de "urgência"** no link (destaque visual na tela pública)
- **Watermark dinâmico** em PDFs compartilhados (com IP e timestamp)
- **Estatísticas agregadas** no dashboard do dono (views por dia, etc.)
- **Suporte a `PRONTUARIO_COMPLETO` paginado** para casos raros com muitos dados

---

## 📚 Referências

- [LGPD — Lei 13.709/2018](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)
- [OWASP — Insecure Direct Object Reference](https://owasp.org/www-community/vulnerabilities/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet)
- [Django REST Framework — Permissions](https://www.django-rest-framework.org/api-guide/permissions/)
- [SimpleJWT — Blacklist](https://django-rest-framework-simplejwt.readthedocs.io/en/latest/blacklist_app.html)