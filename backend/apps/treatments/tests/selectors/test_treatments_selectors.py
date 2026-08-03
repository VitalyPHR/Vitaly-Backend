import datetime
from django.utils import timezone
from apps.treatments.tests.base import BaseTreatmentsTestCase
from apps.treatments.models import (
    Treatment,
    TreatmentSchedule,
    StatusTreatments,
    StatusTreatmentSchedules,
    MedicationInteraction,
    InteractionSeverity,
)
from apps.treatments.selectors.treatment_selectors import (
    get_active_treatments_for_profile,
    get_pending_schedules_for_profile,
    check_medication_interactions,
)


class TreatmentSelectorsTestCase(BaseTreatmentsTestCase):

    def setUp(self):
        super().setUp()
        self.treatment = Treatment.objects.create(
            profile=self.profile,
            medication=self.med_a,
            dosage_instruction="1 comprimido de 12/12h",
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )

    def test_get_active_treatments_for_profile(self):
        """Testa o retorno apenas de tratamentos com status ATIVO."""
        # Cria um tratamento concluído para testar a filtragem
        Treatment.objects.create(
            profile=self.profile,
            medication=self.med_b,
            dosage_instruction="1 comprimido",
            start_datetime=timezone.now(),
            status=StatusTreatments.CONCLUIDO,
        )

        active_treatments = get_active_treatments_for_profile(self.profile)
        self.assertEqual(active_treatments.count(), 1)
        self.assertEqual(active_treatments[0], self.treatment)

    def test_get_pending_schedules_for_profile(self):
        """Testa a busca de horários pendentes do paciente."""
        sched = TreatmentSchedule.objects.create(
            treatment=self.treatment,
            scheduled_datetime=timezone.now() + datetime.timedelta(hours=1),
            status=StatusTreatmentSchedules.PENDENTE,
        )

        pending = get_pending_schedules_for_profile(self.profile)
        self.assertEqual(pending.count(), 1)
        self.assertEqual(pending[0], sched)

    def test_check_medication_interactions(self):
        """Testa a detecção de interações registradas entre dois medicamentos."""
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description="Interação perigosa",
        )

        interactions = check_medication_interactions([str(self.med_a.id), str(self.med_b.id)])
        self.assertEqual(interactions.count(), 1)
        self.assertEqual(interactions[0].severity, InteractionSeverity.GRAVE)
