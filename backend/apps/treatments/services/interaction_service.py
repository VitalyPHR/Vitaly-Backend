from django.db.models import Q, Case, When, IntegerField

from apps.treatments.models import (
    MedicationInteraction,
    InteractionSeverity,
    Treatment,
    MedicationsCatalog,
)


# Ordem de prioridade para exibição (GRAVE primeiro)
SEVERITY_ORDER = {
    InteractionSeverity.GRAVE: 0,
    InteractionSeverity.MODERADA: 1,
    InteractionSeverity.LEVE: 2,
}

SEVERITY_LABEL = {
    InteractionSeverity.GRAVE: 'GRAVE',
    InteractionSeverity.MODERADA: 'MODERADA',
    InteractionSeverity.LEVE: 'LEVE',
}


def check_local_interactions(
    medication: MedicationsCatalog,
    active_treatments,
) -> list[dict]:
    """
    Verifica interações medicamentosas **locais** (tabela MedicationInteraction)
    entre um medicamento candidato e os tratamentos ativos de um perfil.

    Args:
        medication: medicamento novo que está sendo cadastrado.
        active_treatments: queryset ou lista de Treatment ativos do mesmo perfil.
            Tratamentos sem `medication` (custom_medication_name) são ignorados.

    Returns:
        Lista de dicts ordenados por severidade (GRAVE primeiro):
        [
            {
                'severity': 'GRAVE',
                'description': 'Risco de sangramento...',
                'medication': 'Varfarina 5mg',
                'medication_id': '<uuid>',
                'source': 'local',
            },
            ...
        ]
        Retorna [] se não houver interações ou se o medicamento for None.
    """
    if medication is None:
        return []

    # Coleta IDs dos medicamentos dos tratamentos ativos
    # (ignora os que não têm medicamento do catálogo)
    other_medication_ids = [
        t.medication_id
        for t in active_treatments
        if t.medication_id and t.medication_id != medication.id
    ]

    if not other_medication_ids:
        return []

    # Busca todas as interações em que o medicamento candidato participa
    # e o outro lado está entre os medicamentos ativos.
    interactions = (
        MedicationInteraction.objects
        .filter(
            Q(medication_a=medication, medication_b_id__in=other_medication_ids) |
            Q(medication_b=medication, medication_a_id__in=other_medication_ids)
        )
        .select_related('medication_a', 'medication_b')
    )

    results = []
    for inter in interactions:
        # Descobre qual dos dois é "o outro" (não o candidato)
        other_med = (
            inter.medication_b
            if inter.medication_a_id == medication.id
            else inter.medication_a
        )

        results.append({
            'severity': SEVERITY_LABEL.get(inter.severity, inter.severity),
            'description': inter.description or '',
            'medication': other_med.commercial_name,
            'medication_id': str(other_med.id),
            'source': 'local',
        })

    # Ordena por severidade (GRAVE → MODERADA → LEVE) e depois por nome
    results.sort(
        key=lambda r: (
            SEVERITY_ORDER.get(r['severity'], 99),
            r['medication'].lower(),
        )
    )

    return results