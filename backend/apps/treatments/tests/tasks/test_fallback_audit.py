from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from django.contrib.auth import get_user_model

from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import (
    MedicationsCatalog,
    Treatment,
    StatusTreatments,
    SchedulingMode,
)
from apps.treatments.tasks import check_fallback_interactions_task
from apps.sharing.models import AccessAuditLog, AuditAction

User = get_user_model()

FB_PATH = 'apps.treatments.tasks.check_interactions_fallback'


class FallbackAuditTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='t@t.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )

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

        # Tratamento ativo existente (B)
        Treatment.objects.create(
            profile=self.profile, medication=self.med_b,
            dosage_instruction='1x', start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )
        # Tratamento ativo existente (C)
        Treatment.objects.create(
            profile=self.profile, medication=self.med_c,
            dosage_instruction='1x', start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )

        # Tratamento novo (A) que vai disparar a task
        self.treatment = Treatment.objects.create(
            profile=self.profile, medication=self.med_a,
            dosage_instruction='1x', start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )

    # ─────────────────────────────────────────────────────
    def test_audit_log_created_for_each_fallback_call(self):
        """Cada tentativa de consulta externa deve gerar 1 log."""
        with patch(FB_PATH, return_value=[]):
            check_fallback_interactions_task(str(self.treatment.id))

        logs = AccessAuditLog.objects.filter(
            action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
            resource_type='MEDICATION_INTERACTION_FALLBACK',
        )
        # 2 tratamentos ativos (B e C) → 2 consultas externas → 2 logs
        self.assertEqual(logs.count(), 2)

    def test_audit_log_has_correct_fields(self):
        """O log deve ter os campos corretos para LGPD."""
        with patch(FB_PATH, return_value=[]):
            check_fallback_interactions_task(str(self.treatment.id))

        log = AccessAuditLog.objects.filter(
            action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
        ).first()

        self.assertIsNotNone(log)
        self.assertEqual(log.acting_user, self.user)
        self.assertEqual(log.resource_type, 'MEDICATION_INTERACTION_FALLBACK')
        self.assertEqual(log.resource_id, self.treatment.id)
        self.assertIsNotNone(log.created_at)

    def test_audit_log_created_even_if_fallback_fails(self):
        """Mesmo se o fallback levantar exceção, o log deve existir."""
        with patch(FB_PATH, side_effect=Exception('boom')):
            check_fallback_interactions_task(str(self.treatment.id))

        # Ainda assim deve haver 2 logs (um por consulta tentada)
        self.assertEqual(
            AccessAuditLog.objects.filter(
                action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
            ).count(),
            2,
        )

    def test_no_log_when_custom_medication(self):
        """Tratamento com custom_medication_name não gera log."""
        custom = Treatment.objects.create(
            profile=self.profile,
            custom_medication_name='Chá',
            dosage_instruction='1x',
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )
        with patch(FB_PATH, return_value=[]):
            check_fallback_interactions_task(str(custom.id))

        self.assertEqual(
            AccessAuditLog.objects.filter(
                action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
            ).count(),
            0,
        )

    def test_no_log_when_local_covers_everything(self):
        """Se a camada local cobrir tudo, fallback nem é chamado → sem log."""
        from apps.treatments.models import (
            MedicationInteraction, InteractionSeverity,
        )

        # Interação local A ↔ B
        MedicationInteraction.objects.create(
            medication_a=self.med_a, medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE, description='...',
        )
        # Interação local A ↔ C
        MedicationInteraction.objects.create(
            medication_a=self.med_a, medication_b=self.med_c,
            severity=InteractionSeverity.LEVE, description='...',
        )

        with patch(FB_PATH) as mock_fb:
            check_fallback_interactions_task(str(self.treatment.id))
            mock_fb.assert_not_called()  # nada a consultar

        self.assertEqual(
            AccessAuditLog.objects.filter(
                action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
            ).count(),
            0,
        )