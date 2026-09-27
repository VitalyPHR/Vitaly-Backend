from decimal import Decimal
from typing import Optional
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.users.models import Profile
from apps.treatments.models import (
    Treatment,
    TreatmentSchedule,
    StatusTreatments,
    StatusTreatmentSchedules,
    MedicationsCatalog,
)
from apps.treatments.services.interaction_service import check_local_interactions


@transaction.atomic
def create_treatment(
    profile,
    dosage_instruction: str,
    start_datetime,
    medication: MedicationsCatalog = None,
    custom_medication_name: str = None,
    source_document=None,
    prescribing_doctor_name: str = None,
    administration_route: str = None,
    interval_minutes: int = None,
    specific_times=None,
    is_prn: bool = False,
    scheduling_mode: str = 'HORARIO_FIXO',
    tolerance_window_minutes: int = 120,
    end_datetime=None,
    inventory_total_units: int = None,
    units_per_dose='1.00',
    inventory_alert_threshold: int = None,
) -> Treatment:
    """
    Cria um novo tratamento e:
      - Gera os schedules (`generate_schedules`).
      - Roda a verificação **local** de interações (síncrona).
      - Agenda a task assíncrona do fallback CRF-MG via `transaction.on_commit`.

    Os alertas locais ficam disponíveis em `treatment.local_interactions`
    para que o serializer possa expô-los no response.
    """
    if not medication and not custom_medication_name:
        raise ValidationError(
            "É necessário informar um medicamento do catálogo ou um nome customizado."
        )

    remaining_units = inventory_total_units if inventory_total_units is not None else None

    treatment = Treatment.objects.create(
        profile=profile,
        medication=medication,
        custom_medication_name=custom_medication_name,
        source_document=source_document,
        prescribing_doctor_name=prescribing_doctor_name,
        administration_route=administration_route,
        dosage_instruction=dosage_instruction,
        interval_minutes=interval_minutes,
        specific_times=specific_times,
        is_prn=is_prn,
        scheduling_mode=scheduling_mode,
        tolerance_window_minutes=tolerance_window_minutes,
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        inventory_total_units=inventory_total_units,
        inventory_remaining_units=remaining_units,
        units_per_dose=units_per_dose,
        inventory_alert_threshold=inventory_alert_threshold,
        status=StatusTreatments.ATIVO,
    )

    treatment.generate_schedules()

    # ── Interações locais (síncrono) ──────────────────────
    active = (
        Treatment.objects
        .filter(profile=profile, status=StatusTreatments.ATIVO)
        .exclude(id=treatment.id)
        .select_related('medication')
    )
    treatment.local_interactions = check_local_interactions(medication, active)

    # ── Fallback (assíncrono) ────────────────────────────
    from apps.treatments.tasks import check_fallback_interactions_task
    treatment_id = str(treatment.id)
    transaction.on_commit(
        lambda: check_fallback_interactions_task.delay(treatment_id)
    )

    return treatment


@transaction.atomic
def mark_schedule_as_taken(
    schedule: TreatmentSchedule,
    administered_by_user,
    taken_datetime=None
) -> TreatmentSchedule:
    """
    1. Marca o agendamento da dose como TOMADO.
    2. Abate as unidades consumidas do estoque (inventory_remaining_units) do tratamento.
    """
    if schedule.status == StatusTreatmentSchedules.TOMADO:
        raise ValidationError("Esta dose já foi registrada como tomada.")

    now = taken_datetime or timezone.now()
    schedule.status = StatusTreatmentSchedules.TOMADO
    schedule.taken_datetime = now
    schedule.administered_by_user = administered_by_user
    schedule.save()

    # Abatimento de estoque
    treatment = schedule.treatment
    if treatment.inventory_remaining_units is not None:
        doses_units = int(treatment.units_per_dose)
        new_remaining = max(0, treatment.inventory_remaining_units - doses_units)
        treatment.inventory_remaining_units = new_remaining
        treatment.save(update_fields=['inventory_remaining_units', 'updated_at'])

    return schedule