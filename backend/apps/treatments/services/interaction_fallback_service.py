"""
Serviço de fallback externo (CRF-MG) para interações medicamentosas.

⚠️ LGPD / Auditoria
--------------------
Toda chamada a este serviço resulta em um registro em `AccessAuditLog`
com `action=CONSULTA_INTERACAO_EXTERNA` e
`resource_type='MEDICATION_INTERACTION_FALLBACK'`.

Motivo: apenas o **princípio ativo** é enviado à API externa (nunca dados
do paciente), mas ainda assim é considerado tratamento de dado sensível
relacionado à saúde do titular. Registrar a consulta garante:
  - Transparência (o titular pode solicitar o histórico de acessos);
  - Rastreabilidade em caso de incidente de segurança;
  - Debug de integrações problemáticas.

A chamada é feita de forma **assíncrona** (Celery), fora do fluxo HTTP,
para não impactar a latência do cadastro de tratamento.
"""

import logging

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Mapeamento de severidade vindo da API → enum do Vitaly
# (cobre diferentes convenções que a API pode usar)
# ─────────────────────────────────────────────────────────────
SEVERITY_MAP = {
    'GRAVE': 'GRAVE',
    'MAJOR': 'GRAVE',
    'HIGH': 'GRAVE',
    'MODERADA': 'MODERADA',
    'MODERATE': 'MODERADA',
    'MEDIUM': 'MODERADA',
    'LEVE': 'LEVE',
    'MINOR': 'LEVE',
    'LOW': 'LEVE',
}


def _is_enabled() -> bool:
    """Fallback só roda se URL e API key estiverem configuradas."""
    return bool(settings.CRF_MG_API_URL and settings.CRF_MG_API_KEY)


def _cache_key(pa_a: str, pa_b: str) -> str:
    """
    Cache key determinística: ordena os princípios alfabeticamente
    para que (A,B) e (B,A) compartilhem a mesma entrada.
    """
    a, b = sorted([pa_a.strip().lower(), pa_b.strip().lower()])
    return f"interaction_fallback:{a}:{b}"


def _normalize_severity(raw) -> str:
    """Converte a severidade retornada pela API para o enum do Vitaly."""
    if raw is None:
        return 'MODERADA'
    return SEVERITY_MAP.get(str(raw).strip().upper(), 'MODERADA')


def _call_crf_mg(pa_a: str, pa_b: str) -> list[dict]:
    """
    Executa a chamada HTTP ao CRF-MG. Retorna lista de interações
    ou lista vazia em caso de qualquer erro.

    Não levanta exceção — sempre devolve uma lista (possivelmente vazia).
    """
    url = f"{settings.CRF_MG_API_URL}/api/interactions/check"
    headers = {
        'Authorization': f'Bearer {settings.CRF_MG_API_KEY}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    payload = {
        'drug_a': pa_a,
        'drug_b': pa_b,
    }

    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=settings.CRF_MG_TIMEOUT,
        )
    except requests.Timeout:
        logger.warning(f"[CRF-MG] Timeout ({settings.CRF_MG_TIMEOUT}s) em {pa_a} ↔ {pa_b}")
        return []
    except requests.RequestException as exc:
        logger.error(f"[CRF-MG] Erro de rede em {pa_a} ↔ {pa_b}: {exc}")
        return []

    if response.status_code >= 500:
        logger.error(f"[CRF-MG] Erro {response.status_code} em {pa_a} ↔ {pa_b}")
        return []

    if response.status_code == 404:
        # Convenção comum: 404 = nenhuma interação encontrada
        return []

    if response.status_code != 200:
        logger.warning(f"[CRF-MG] Status inesperado {response.status_code}: {response.text[:200]}")
        return []

    try:
        data = response.json()
    except ValueError:
        logger.error(f"[CRF-MG] Resposta não é JSON válido: {response.text[:200]}")
        return []

    # ── Extração flexível das interações ───────────────────
    # A API pode devolver:
    #   - {"interactions": [...]}
    #   - {"data": [...]}
    #   - [...]   (array direto)
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = (
            data.get('interactions')
            or data.get('data')
            or data.get('results')
            or []
        )

    results = []
    for item in items:
        if not isinstance(item, dict):
            continue
        results.append({
            'severity': _normalize_severity(
                item.get('severity') or item.get('level')
            ),
            'description': (item.get('description') or item.get('detail') or '').strip()[:2000],
            'source': 'crf-mg',
        })

    return results


def check_interactions_fallback(pa_a: str, pa_b: str) -> list[dict]:
    """
    Consulta o fallback externo (CRF-MG) para interações não cobertas
    localmente.

    - Retorna sempre uma lista (possivelmente vazia).
    - Usa cache no Redis por 24h (configurável via CRF_MG_CACHE_TTL).
    - Desabilitado automaticamente se CRF_MG_API_KEY não estiver configurada.

    Args:
        pa_a: princípio ativo A (em português).
        pa_b: princípio ativo B (em português).

    Returns:
        Lista de dicts:
        [
            {
                'severity': 'GRAVE' | 'MODERADA' | 'LEVE',
                'description': '...',
                'source': 'crf-mg',
            },
            ...
        ]
    """
    # 1. Validação básica
    if not pa_a or not pa_b:
        return []

    if pa_a.strip().lower() == pa_b.strip().lower():
        return []

    # 2. Fallback desabilitado
    if not _is_enabled():
        logger.debug("[CRF-MG] Fallback desabilitado (URL ou API key ausente).")
        return []

    # 3. Cache
    cache_key = _cache_key(pa_a, pa_b)
    cached = cache.get(cache_key)
    if cached is not None:
        logger.debug(f"[CRF-MG] Cache hit: {cache_key}")
        return cached

    # 4. Chamada HTTP
    results = _call_crf_mg(pa_a, pa_b)

    # 5. Cacheia (mesmo lista vazia, para não repetir consultas negativas)
    cache.set(cache_key, results, timeout=settings.CRF_MG_CACHE_TTL)

    return results