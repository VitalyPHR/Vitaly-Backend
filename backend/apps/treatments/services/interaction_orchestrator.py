import logging

from apps.treatments.models import MedicationsCatalog
from apps.treatments.services.interaction_service import check_local_interactions
from apps.treatments.services.interaction_fallback_service import (
    check_interactions_fallback,
)


logger = logging.getLogger(__name__)


# Ordem de prioridade para exibição (GRAVE primeiro)
SEVERITY_ORDER = {
    'GRAVE': 0,
    'MODERADA': 1,
    'LEVE': 2,
}


def check_all_interactions(
    medication: MedicationsCatalog,
    active_treatments,
) -> list[dict]:
    """
    Ponto único de entrada para verificação de interações medicamentosas.

    Estratégia em duas camadas:
        1. **Camada 2 (local)** — consulta a tabela `MedicationInteraction`.
           Rápida, sem dependência externa.
        2. **Camada 3 (fallback CRF-MG)** — acionada apenas para os tratamentos
           que a Camada 2 não cobriu, e somente se ambos os medicamentos
           possuírem `active_principle`.

    A resposta final é deduplicada (local tem precedência) e ordenada
    por severidade (GRAVE → MODERADA → LEVE).

    Args:
        medication: medicamento candidato (novo cadastro/edição).
        active_treatments: queryset ou lista de `Treatment` ativos do perfil.

    Returns:
        Lista de dicts:
        [
            {
                'severity': 'GRAVE' | 'MODERADA' | 'LEVE',
                'description': '...',
                'medication': 'Nome comercial',
                'medication_id': '<uuid>',
                'source': 'local' | 'crf-mg',
            },
            ...
        ]
        Retorna [] se não houver interações ou se `medication` for None.
    """
    if medication is None:
        return []

    # ── Camada 2: interações locais ────────────────────────
    local_alerts = check_local_interactions(medication, active_treatments)
    local_covered_ids = {alert['medication_id'] for alert in local_alerts}

    # ── Camada 3: fallback para tratamentos não cobertos ──
    fallback_alerts: list[dict] = []

    if medication.active_principle:
        for treatment in active_treatments:
            # Ignora tratamentos sem medicamento do catálogo
            if not treatment.medication_id:
                continue

            # Já coberto pela Camada 2 → não consulta fallback
            if str(treatment.medication_id) in local_covered_ids:
                continue

            other_med = treatment.medication
            if not other_med or not other_med.active_principle:
                continue

            # Consulta o fallback externo (já tem cache + tratamento de erro)
            try: 
                fb_results = check_interactions_fallback(
                    medication.active_principle,
                    other_med.active_principle,
                )
            except Exception as exc:
                logger.exception(f"[Orchestrator] Fallback falhou para {other_med.id}: {exc}")
                continue

            for alert in fb_results:
                fallback_alerts.append({
                    'severity': alert.get('severity', 'MODERADA'),
                    'description': alert.get('description', ''),
                    'medication': other_med.commercial_name,
                    'medication_id': str(other_med.id),
                    'source': alert.get('source', 'crf-mg'),
                })

    # ── Deduplicação (local tem precedência) ──────────────
    combined: list[dict] = []
    seen_medication_ids: set[str] = set()

    for alert in local_alerts + fallback_alerts:
        key = alert['medication_id']
        if key in seen_medication_ids:
            logger.debug(f"[Orchestrator] Duplicata ignorada: {key}")
            continue
        seen_medication_ids.add(key)
        combined.append(alert)

    # ── Ordenação por severidade ──────────────────────────
    combined.sort(
        key=lambda a: (
            SEVERITY_ORDER.get(a.get('severity', 'MODERADA'), 99),
            a.get('medication', '').lower(),
        )
    )

    return combined