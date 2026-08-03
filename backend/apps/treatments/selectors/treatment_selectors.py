from typing import List, Optional
from django.db.models import QuerySet, Q
from django.utils import timezone
from apps.records.models import Profile
from apps.treatments.models import (
    Treatment,
    TreatmentSchedule,
    StatusTreatments,
    StatusTreatmentSchedules,
    MedicationInteraction,
)


def get_active_treatments_for_profile(profile: Profile) -> QuerySet[Treatment]:
    """Retorna todos os tratamentos ativos de um perfil com pré-carregamento do medicamento."""
    return Treatment.objects.filter(
        profile=profile,
        status=StatusTreatments.ATIVO
    ).select_related('medication', 'source_document')


def get_pending_schedules_for_profile(
    profile: Profile,
    start_dt=None,
    end_dt=None
) -> QuerySet[TreatmentSchedule]:
    """Busca as doses pendentes do perfil em uma janela de tempo opcional."""
    queryset = TreatmentSchedule.objects.filter(
        treatment__profile=profile,
        status=StatusTreatmentSchedules.PENDENTE
    ).select_related('treatment', 'treatment__medication')

    if start_dt:
        queryset = queryset.filter(scheduled_datetime__gte=start_dt)
    if end_dt:
        queryset = queryset.filter(scheduled_datetime__lte=end_dt)

    return queryset.order_by('scheduled_datetime')


def check_medication_interactions(medication_ids: List[str]) -> QuerySet[MedicationInteraction]:
    """
    Verifica se existem interações cadastradas entre uma lista de medicamentos do catálogo.
    """
    if len(medication_ids) < 2:
        return MedicationInteraction.objects.none()

    return MedicationInteraction.objects.filter(
        (Q(medication_a_id__in=medication_ids) & Q(medication_b_id__in=medication_ids))
    ).select_related('medication_a', 'medication_b')