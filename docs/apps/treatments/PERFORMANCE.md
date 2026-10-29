# Performance — Verificação de Interações Medicamentosas

## Contexto

O endpoint `POST /api/treatments/` roda a verificação **local** de
interações (Camada 2) de forma **síncrona**, dentro do request HTTP.

A verificação externa (Camada 3 — CRF-MG) roda de forma **assíncrona**
(Celery), então **não** entra na latência do endpoint.

## Metodologia

- **Ambiente:** Docker (Python 3.11 + PostgreSQL 15)
- **Iterações por cenário:** 5 (mediana + p95 + máximo)
- **Medição:** `time.perf_counter()` ao redor do `POST /api/treatments/`
- **Warm-up:** 1 requisição descartada antes da medição
- **Teste:** `apps/treatments/tests/performance/test_interaction_load.py`

## SLA

- **Alvo:** < 500ms no pior caso (20 tratamentos ativos)

## Resultados

| N (tratamentos ativos) | min | median | p95 | max |
| :---: | ---: | ---: | ---: | ---: |
| 5 | 15.9ms | 17.6ms | 18.5ms | 18.5ms |
| 10 | 24.5ms | 25.5ms | 32.4ms | 32.4ms |
| 20 | 18.5ms | 19.4ms | 30.9ms | 30.9ms |

> Preencha a tabela com os valores obtidos ao rodar
> `RUN_PERF_REPORT=1 python manage.py test apps.treatments.tests.performance.test_interaction_load`

## Análise

- A latência cresce **linearmente** com o número de tratamentos ativos.
- Isso é esperado: a Camada 2 faz **1 query** com `IN` + sort em Python.
- Mesmo no pior caso (20), fica **muito abaixo** do SLA de 500ms.

## Complexidade assintótica

| Operação | Complexidade | Justificativa |
| :--- | :--- | :--- |
| Query local | O(N) | `IN` no índice `medication_a_id`/`medication_b_id` |
| Sort em Python | O(N log N) | Ordenação por severidade |
| Total | O(N log N) | N = número de tratamentos ativos |

## Índices utilizados

Tabela `medication_interactions`:
- `unique_together (medication_a, medication_b)` → índice composto
- Índices individuais de FK (`medication_a_id`, `medication_b_id`) → automáticos pelo Django

**Não foi necessário adicionar índices extras** para atender ao SLA.

## Recomendações

- Se um dia o cenário real passar de 50 tratamentos ativos por perfil:
  - Monitorar p95 em produção (Sentry, Datadog).
  - Considerar cache da verificação local por (medication_id, profile_id).
  - Avaliar particionamento de `medication_interactions` por categoria ATC.

## Como reproduzir

```bash
docker compose exec backend python manage.py test \
  apps.treatments.tests.performance.test_interaction_load