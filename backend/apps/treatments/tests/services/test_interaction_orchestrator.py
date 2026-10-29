from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
    Treatment,
    StatusTreatments,
)
from apps.treatments.services.interaction_orchestrator import (
    check_all_interactions,
)


# Caminho completo para patch
FB_PATH = 'apps.treatments.services.interaction_orchestrator.check_interactions_fallback'


class OrchestratorTest(TestCase):
    def setUp(self):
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

        # Medicamentos
        self.med_a = MedicationsCatalog.objects.create(
            commercial_name='Medicamento A', active_principle='Principio A',
            anvisa_registration='1000000000001',
        )
        self.med_b = MedicationsCatalog.objects.create(
            commercial_name='Medicamento B', active_principle='Principio B',
            anvisa_registration='1000000000002',
        )
        self.med_c = MedicationsCatalog.objects.create(
            commercial_name='Medicamento C', active_principle='Principio C',
            anvisa_registration='1000000000003',
        )
        self.med_d = MedicationsCatalog.objects.create(
            commercial_name='Medicamento D', active_principle='Principio D',
            anvisa_registration='1000000000004',
        )

    def _create_treatment(self, medication):
        return Treatment.objects.create(
            profile=self.profile,
            medication=medication,
            dosage_instruction='1 comprimido',
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )

    def _active_treatments(self):
        return Treatment.objects.filter(profile=self.profile)

    # ─────────────────────────────────────────────────────
    # TESTES BÁSICOS
    # ─────────────────────────────────────────────────────
    def test_returns_empty_if_medication_none(self):
        self._create_treatment(self.med_b)
        self.assertEqual(check_all_interactions(None, self._active_treatments()), [])

    def test_returns_empty_if_no_active_treatments(self):
        self.assertEqual(check_all_interactions(self.med_a, []), [])

    def test_no_interactions_returns_empty(self):
        """Sem interações locais nem fallback → lista vazia."""
        self._create_treatment(self.med_d)
        with patch(FB_PATH, return_value=[]):
            result = check_all_interactions(self.med_a, self._active_treatments())
        self.assertEqual(result, [])

    # ─────────────────────────────────────────────────────
    # CAMADA 2 (LOCAL)
    # ─────────────────────────────────────────────────────
    def test_local_only(self):
        """Interação só na camada local."""
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description='Interação grave A-B',
        )
        self._create_treatment(self.med_b)

        with patch(FB_PATH) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            mock_fb.assert_not_called()  # local cobriu, fallback nem é chamado

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['severity'], 'GRAVE')
        self.assertEqual(result[0]['source'], 'local')
        self.assertEqual(result[0]['medication'], 'Medicamento B')

    # ─────────────────────────────────────────────────────
    # CAMADA 3 (FALLBACK)
    # ─────────────────────────────────────────────────────
    def test_fallback_only(self):
        """Sem interação local → fallback é acionado e resultado é enriquecido."""
        self._create_treatment(self.med_c)

        fake_fallback = [
            {
                'severity': 'MODERADA',
                'description': 'Interação via CRF-MG',
                'source': 'crf-mg',
            }
        ]

        with patch(FB_PATH, return_value=fake_fallback) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            mock_fb.assert_called_once_with('Principio A', 'Principio C')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['severity'], 'MODERADA')
        self.assertEqual(result[0]['source'], 'crf-mg')
        self.assertEqual(result[0]['medication'], 'Medicamento C')
        self.assertEqual(result[0]['medication_id'], str(self.med_c.id))

    def test_skip_fallback_when_no_active_principle(self):
        """Se o candidato não tem princípio ativo, fallback não roda."""
        self.med_a.active_principle = ''
        self.med_a.save()
        self._create_treatment(self.med_b)

        with patch(FB_PATH) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            mock_fb.assert_not_called()

        self.assertEqual(result, [])

    def test_skip_fallback_when_other_has_no_principle(self):
        """Se o outro medicamento não tem princípio ativo, fallback não roda."""
        self.med_b.active_principle = ''
        self.med_b.save()
        self._create_treatment(self.med_b)

        with patch(FB_PATH) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            mock_fb.assert_not_called()

        self.assertEqual(result, [])

    # ─────────────────────────────────────────────────────
    # COMBINAÇÃO DAS DUAS CAMADAS
    # ─────────────────────────────────────────────────────
    def test_local_and_fallback_combined(self):
        """Local cobre B; fallback cobre C. Resultado tem os dois."""
        # Interação local A ↔ B
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description='Local grave A-B',
        )
        self._create_treatment(self.med_b)
        self._create_treatment(self.med_c)

        fake_fallback = [
            {'severity': 'LEVE', 'description': 'Fallback A-C', 'source': 'crf-mg'}
        ]

        with patch(FB_PATH, return_value=fake_fallback) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            # Fallback só deve ser chamado para C (B foi coberto localmente)
            mock_fb.assert_called_once_with('Principio A', 'Principio C')

        self.assertEqual(len(result), 2)
        # Ordenação: GRAVE antes de LEVE
        self.assertEqual(result[0]['severity'], 'GRAVE')
        self.assertEqual(result[0]['source'], 'local')
        self.assertEqual(result[1]['severity'], 'LEVE')
        self.assertEqual(result[1]['source'], 'crf-mg')

    # ─────────────────────────────────────────────────────
    # DEDUPLICAÇÃO
    # ─────────────────────────────────────────────────────
    def test_dedup_local_wins_over_fallback(self):
        """
        Mesmo medicamento retornado por local e fallback → mantém só o local.
        Forçamos isso usando DOIS tratamentos com o MESMO medicamento (med_b),
        um coberto por local e outro que dispararia fallback.
        """
        # Local cobre A ↔ B (mas o dedup é por medication_id, então:
        # apenas o primeiro tratamento de B será considerado)
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description='Local A-B',
        )
        self._create_treatment(self.med_b)

        # Fallback também retornaria algo para A-B, mas não deve ser consultado
        fake_fallback = [
            {'severity': 'LEVE', 'description': 'Fallback A-B', 'source': 'crf-mg'}
        ]

        with patch(FB_PATH, return_value=fake_fallback) as mock_fb:
            result = check_all_interactions(self.med_a, self._active_treatments())
            # local cobriu B → fallback nem chamado
            mock_fb.assert_not_called()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['source'], 'local')

    # ─────────────────────────────────────────────────────
    # ORDENAÇÃO
    # ─────────────────────────────────────────────────────
    def test_sorting_by_severity_and_name(self):
        """GRAVE → MODERADA → LEVE, e alfabético dentro do mesmo nível."""
        # Local: A ↔ C (LEVE)
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_c,
            severity=InteractionSeverity.LEVE,
            description='Local A-C',
        )
        self._create_treatment(self.med_c)

        # Local: A ↔ D (GRAVE)
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_d,
            severity=InteractionSeverity.GRAVE,
            description='Local A-D',
        )
        self._create_treatment(self.med_d)

        # Fallback: A ↔ B (MODERADA)
        self._create_treatment(self.med_b)
        fake_fallback = [
            {'severity': 'MODERADA', 'description': 'Fallback A-B', 'source': 'crf-mg'}
        ]

        with patch(FB_PATH, return_value=fake_fallback):
            result = check_all_interactions(self.med_a, self._active_treatments())

        self.assertEqual(len(result), 3)
        self.assertEqual([r['severity'] for r in result], ['GRAVE', 'MODERADA', 'LEVE'])
        self.assertEqual(result[0]['medication'], 'Medicamento D')
        self.assertEqual(result[1]['medication'], 'Medicamento B')
        self.assertEqual(result[2]['medication'], 'Medicamento C')

    # ─────────────────────────────────────────────────────
    # ERROS NO FALLBACK NÃO QUEBRAM
    # ─────────────────────────────────────────────────────
    def test_fallback_exception_does_not_break(self):
        """Se o fallback explodir, o orquestrador continua com o que tem."""
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_c,
            severity=InteractionSeverity.GRAVE,
            description='Local A-C',
        )
        self._create_treatment(self.med_c)  # coberto por local
        self._create_treatment(self.med_b)  # dependeria de fallback

        with patch(FB_PATH, side_effect=Exception('boom')):
            result = check_all_interactions(self.med_a, self._active_treatments())
            
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['source'], 'local')