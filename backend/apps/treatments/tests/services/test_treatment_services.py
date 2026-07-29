import datetime
from decimal import Decimal
from django.utils import timezone
from django.core.exceptions import ValidationError
from apps.treatments.tests.base import BaseTreatmentsTestCase
from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules
from apps.treatments.services.treatment_services import (
    create_treatment,
    mark_schedule_as_taken,
)


class TreatmentServicesTestCase(BaseTreatmentsTestCase):

    def test_create_treatment_validation(self):
        """Garante que a criação sem medicamento ou nome customizado lance exceção."""
        with self.assertRaises(ValidationError):
            create_treatment(
                profile=self.profile,
                dosage_instruction="Tomar sem nome de med",
                start_datetime=timezone.now()
            )

    def test_mark_schedule_as_taken_and_deduct_inventory(self):
        """Testa se a confirmação de tomada da dose abate o estoque corretamente."""
        treatment = create_treatment(
            profile=self.profile,
            medication=self.med_a,
            dosage_instruction="1 comprimido",
            start_datetime=timezone.now(),
            inventory_total_units=30,
            units_per_dose=Decimal('1.00')
        )

        schedule = TreatmentSchedule.objects.create(
            treatment=treatment,
            scheduled_datetime=timezone.now(),
            status=StatusTreatmentSchedules.PENDENTE
        )

        # Executa o serviço
        updated_schedule = mark_schedule_as_taken(
            schedule=schedule,
            administered_by_user=self.user
        )

        self.assertEqual(updated_schedule.status, StatusTreatmentSchedules.TOMADO)
        self.assertEqual(updated_schedule.administered_by_user, self.user)

        # Valida abatimento do estoque (30 - 1 = 29)
        treatment.refresh_from_db()
        self.assertEqual(treatment.inventory_remaining_units, 29)