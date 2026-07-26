from ..base import BaseTreatmentsTestCase
from apps.treatments.models import MedicationInteraction, InteractionSeverity
from django.db import IntegrityError


class MedicationsInteractionTestCase(BaseTreatmentsTestCase):
    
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