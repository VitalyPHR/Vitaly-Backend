from decimal import Decimal
from typing import Optional
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.records.models import Profile
from apps.treatments.models import (
    Treatment,
    TreatmentSchedule,
    StatusTreatments,
    StatusTreatmentSchedules,
    MedicationsCatalog,
)


@transaction.atomic
def create_treatment(
    profile: Profile,
    dosage_instruction: str,
    start_datetime,
    medication: Optional[MedicationsCatalog] = None,
    custom_medication_name: Optional[str] = None,
    inventory_total_units: Optional[int] = None,
    units_per_dose: Decimal = Decimal('1.00'),
    inventory_alert_threshold: Optional[int] = None,
    end_datetime=None,
    scheduling_mode: str = 'HORARIO_FIXO',
) -> Treatment:
    """Cria um novo tratamento para o perfil."""
    if not medication and not custom_medication_name:
        raise ValidationError("É necessário informar um medicamento do catálogo ou um nome customizado.")

    remaining_units = inventory_total_units if inventory_total_units is not None else None

    treatment = Treatment.objects.create(
        profile=profile,
        medication=medication,
        custom_medication_name=custom_medication_name,
        dosage_instruction=dosage_instruction,
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        inventory_total_units=inventory_total_units,
        inventory_remaining_units=remaining_units,
        units_per_dose=units_per_dose,
        inventory_alert_threshold=inventory_alert_threshold,
        scheduling_mode=scheduling_mode,
        status=StatusTreatments.ATIVO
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