from ..base import BaseTreatmentsTestCase
from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules, Treatment
from django.utils import timezone
import datetime


class TreatmentsScheduleTestCase(BaseTreatmentsTestCase):

    def test_treatment_schedule_flow(self):
        """Testa o ciclo de vida do agendamento de uma dose."""
        # Cria o tratamento base
        treatment = Treatment.objects.create(
            profile=self.profile,
            medication=self.med_b,
            dosage_instruction="1 comprimido ao dia",
            start_datetime=timezone.now(),
        )

        # Cria um agendamento pendente para esse tratamento
        schedule = TreatmentSchedule.objects.create(
            treatment=treatment,
            scheduled_datetime=timezone.now() + datetime.timedelta(hours=2),
            status=StatusTreatmentSchedules.PENDENTE,
        )
        self.assertEqual(schedule.status, StatusTreatmentSchedules.PENDENTE)
        self.assertFalse(schedule.treatment.is_prn)  # Valida o valor default do treatment associado

        # Simula o paciente tomando o medicamento
        schedule.status = StatusTreatmentSchedules.TOMADO
        schedule.taken_datetime = timezone.now()
        schedule.administered_by_user = self.user
        schedule.save()

        # Atualiza a instância vinda do banco e valida
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, StatusTreatmentSchedules.TOMADO)
        self.assertEqual(schedule.administered_by_user, self.user)
