import datetime
from django.test import TestCase
from django.utils import timezone

from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
    Treatment,
    StatusTreatments,
    SchedulingMode,
)
from apps.treatments.services.interaction_service import check_local_interactions


class CheckLocalInteractionsTest(TestCase):
    def setUp(self):
        # ── Dados base ─────────────────────────────
        from django.contrib.auth import get_user_model
        User = get_user_model()

        self.user = User.objects.create_user(email='t@t.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )

        # ── Medicamentos ──────────────────────────
        self.med_a = MedicationsCatalog.objects.create(
            commercial_name='A', active_principle='Principio A',
            anvisa_registration='1000000000001',
        )
        self.med_b = MedicationsCatalog.objects.create(
            commercial_name='B', active_principle='Principio B',
            anvisa_registration='1000000000002',
        )
        self.med_c = MedicationsCatalog.objects.create(
            commercial_name='C', active_principle='Principio C',
            anvisa_registration='1000000000003',
        )
        self.med_d = MedicationsCatalog.objects.create(
            commercial_name='D', active_principle='Principio D',
            anvisa_registration='1000000000004',
        )

        # ── Interações cadastradas ────────────────
        # A ↔ B: GRAVE
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description='Interação grave A-B',
        )
        # A ↔ C: LEVE (ordem invertida proposital)
        MedicationInteraction.objects.create(
            medication_a=self.med_c,
            medication_b=self.med_a,
            severity=InteractionSeverity.LEVE,
            description='Interação leve A-C',
        )
        # A ↔ D: MODERADA
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_d,
            severity=InteractionSeverity.MODERADA,
            description='Interação moderada A-D',
        )

    def _create_treatment(self, medication):
        return Treatment.objects.create(
            profile=self.profile,
            medication=medication,
            dosage_instruction='1 comprimido',
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )

    # ── TESTES ──────────────────────────────────
    def test_finds_and_orders_by_severity(self):
        """Retorna as 3 interações ordenadas: GRAVE, MODERADA, LEVE."""
        # B, C, D estão ativos; A é o candidato
        self._create_treatment(self.med_b)
        self._create_treatment(self.med_c)
        self._create_treatment(self.med_d)

        result = check_local_interactions(
            self.med_a,
            Treatment.objects.filter(profile=self.profile),
        )

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]['severity'], 'GRAVE')
        self.assertEqual(result[1]['severity'], 'MODERADA')
        self.assertEqual(result[2]['severity'], 'LEVE')

    def test_medication_name_and_source(self):
        """Cada item deve trazer o nome do outro medicamento e source='local'."""
        self._create_treatment(self.med_b)

        result = check_local_interactions(
            self.med_a,
            Treatment.objects.filter(profile=self.profile),
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['medication'], 'B')
        self.assertEqual(result[0]['medication_id'], str(self.med_b.id))
        self.assertEqual(result[0]['source'], 'local')
        self.assertEqual(result[0]['description'], 'Interação grave A-B')

    def test_no_interactions(self):
        """Sem interações cadastradas → lista vazia."""
        # Cria um medicamento sem nenhuma interação com A
        med_x = MedicationsCatalog.objects.create(
            commercial_name='X', active_principle='Principio X',
            anvisa_registration='1000000000099',
        )
        self._create_treatment(med_x)

        result = check_local_interactions(
            self.med_a,
            Treatment.objects.filter(profile=self.profile),
        )
        self.assertEqual(result, [])

    def test_skips_treatments_without_medication(self):
        """Tratamentos com custom_medication_name (sem FK) são ignorados."""
        Treatment.objects.create(
            profile=self.profile,
            custom_medication_name='Remédio Caseiro',
            dosage_instruction='1 colher',
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )
        self._create_treatment(self.med_b)

        result = check_local_interactions(
            self.med_a,
            Treatment.objects.filter(profile=self.profile),
        )
        # Só deve achar A ↔ B (1 interação)
        self.assertEqual(len(result), 1)

    def test_skips_same_medication(self):
        """Não deve considerar o próprio tratamento como interação."""
        self._create_treatment(self.med_a)  # mesmo medicamento do candidato

        result = check_local_interactions(
            self.med_a,
            Treatment.objects.filter(profile=self.profile),
        )
        self.assertEqual(result, [])

    def test_returns_empty_if_medication_is_none(self):
        """Se o candidato não tiver medicamento, retorna []."""
        self._create_treatment(self.med_b)
        result = check_local_interactions(
            None,
            Treatment.objects.filter(profile=self.profile),
        )
        self.assertEqual(result, [])

    def test_returns_empty_if_no_active_treatments(self):
        """Sem tratamentos ativos → lista vazia (sem query inútil)."""
        result = check_local_interactions(self.med_a, [])
        self.assertEqual(result, [])