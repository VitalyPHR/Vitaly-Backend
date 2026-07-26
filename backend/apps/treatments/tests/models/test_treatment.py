from ..base import BaseTreatmentsTestCase
from django.db import IntegrityError
from apps.treatments.models import MedicationInteraction, InteractionSeverity, Treatment, StatusTreatments, SchedulingMode
import datetime
from django.utils import timezone


class TreatmentsModelsTestCase(BaseTreatmentsTestCase):
    
    def test_treatment_creation_with_array_field(self):
        """Testa a criação de um tratamento preenchendo o ArrayField de horários do Postgres."""
        times_list = [datetime.time(8, 0), datetime.time(14, 0), datetime.time(20, 0)]
        
        treatment = Treatment.objects.create(
            profile=self.profile,
            medication=self.med_a,
            dosage_instruction="Tomar 1 comprimido de 8 em 8 horas",
            specific_times=times_list, # Testando o TIME[] do PostgreSQL
            scheduling_mode=SchedulingMode.HORARIO_FIXO,
            start_datetime=timezone.now(),
            end_datetime=timezone.now() + datetime.timedelta(days=7),
            status=StatusTreatments.ATIVO
        )

        self.assertEqual(treatment.status, StatusTreatments.ATIVO)
        self.assertEqual(len(treatment.specific_times), 3)
        self.assertEqual(treatment.specific_times[0], datetime.time(8, 0))


    def test_medication_interaction_success(self):
        """Testa o registro bem-sucedido de uma interação medicamentosa."""
        interaction = MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.MODERADA,
            description="Pode aumentar o risco de efeitos colaterais gastrointestinais."
        )
        self.assertEqual(interaction.severity, InteractionSeverity.MODERADA)

    def test_medication_interaction_unique_together(self):
        """Testa se o banco impede duplicidade da mesma dupla de medicamentos."""
        # Cria a primeira interação
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.LEVE
        )
        # Tentar duplicar exatamente a mesma relação A e B deve falhar
        with self.assertRaises(IntegrityError):
            MedicationInteraction.objects.create(
                medication_a=self.med_a,
                medication_b=self.med_b,
                severity=InteractionSeverity.GRAVE
            )

    def test_medication_self_interaction_constraint(self):
        """Testa a CheckConstraint: um medicamento NÃO pode interagir com ele mesmo."""
        with self.assertRaises(IntegrityError):
            MedicationInteraction.objects.create(
                medication_a=self.med_a,
                medication_b=self.med_a,  # Medicamento A interagindo com Medicamento A
                severity=InteractionSeverity.GRAVE,
                description="Erro conceitual: auto-interação."
            )