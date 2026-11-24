from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status

from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import CaregiverLink, CaregiverPermissionLevel, StatusCaregiver
from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
    Treatment,
    StatusTreatments,
    SchedulingMode,
)

User = get_user_model()


class TreatmentInteractionIntegrationTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='t@t.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        self.client.force_authenticate(user=self.user)

        self.med_a = MedicationsCatalog.objects.create(
            commercial_name='A', active_principle='Principio A',
            anvisa_registration='1000000000001',
        )
        self.med_b = MedicationsCatalog.objects.create(
            commercial_name='B', active_principle='Principio B',
            anvisa_registration='1000000000002',
        )

        self.url = reverse('treatment-list-create')

    def _payload(self, medication):
        return {
            'profile': str(self.profile.id),
            'medication': str(medication.id),
            'dosage_instruction': '1 comprimido',
            'scheduling_mode': SchedulingMode.HORARIO_FIXO,
            'specific_times': ['08:00'],
            'start_datetime': timezone.now().isoformat(),
            'end_datetime': (timezone.now() + timezone.timedelta(days=1)).isoformat(),
        }

    def _existing_active_treatment(self, medication):
        t = Treatment.objects.create(
            profile=self.profile,
            medication=medication,
            dosage_instruction='1 comprimido',
            start_datetime=timezone.now(),
            status=StatusTreatments.ATIVO,
        )
        return t

    def test_profile_lists_enforce_caregiver_permissions(self):
        self._existing_active_treatment(self.med_a)
        endpoints = [self.url, reverse('treatment-schedule-list')]
        params = {'profile_id': self.profile.pk}
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint, access='owner'):
                self.assertEqual(self.client.get(endpoint, params).status_code, 200)

        caregiver = User.objects.create_user(email='caregiver@example.invalid')
        self.client.force_authenticate(user=caregiver)
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint, access='unlinked'):
                self.assertEqual(self.client.get(endpoint, params).status_code, 403)

        link = CaregiverLink.objects.create(
            caregiver_user=caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.APENAS_EMERGENCIA,
            status=StatusCaregiver.ATIVO,
        )
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint, access='emergency'):
                self.assertEqual(self.client.get(endpoint, params).status_code, 403)

        link.permission_level = CaregiverPermissionLevel.VISUALIZACAO
        link.save(update_fields=['permission_level'])
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint, access='read'):
                self.assertEqual(self.client.get(endpoint, params).status_code, 200)

    # ─────────────────────────────────────────────────────
    # TESTE 1: Local interaction appears in response
    # ─────────────────────────────────────────────────────
    def test_create_with_local_interaction_returns_alert(self):
        """Cadastro com interação local deve retornar campo `interactions`."""
        # Já existe tratamento ativo com med_b
        self._existing_active_treatment(self.med_b)

        # Interação local A ↔ B
        MedicationInteraction.objects.create(
            medication_a=self.med_a,
            medication_b=self.med_b,
            severity=InteractionSeverity.GRAVE,
            description='Risco grave',
        )

        with patch('apps.treatments.tasks.check_fallback_interactions_task.delay'):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, self._payload(self.med_a), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('interactions', response.data)
        self.assertEqual(len(response.data['interactions']), 1)
        self.assertEqual(response.data['interactions'][0]['severity'], 'GRAVE')
        self.assertEqual(response.data['interactions'][0]['medication'], 'B')
        self.assertEqual(response.data['interactions'][0]['source'], 'local')

    # ─────────────────────────────────────────────────────
    # TESTE 2: Fallback task scheduled
    # ─────────────────────────────────────────────────────
    def test_create_schedules_fallback_task(self):
        """Criação de tratamento deve enfileirar a task do fallback."""
        with patch('apps.treatments.tasks.check_fallback_interactions_task.delay') as mock_delay:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, self._payload(self.med_a), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_delay.assert_called_once()
        # O argumento é o ID do tratamento recém-criado
        treatment = Treatment.objects.get(id=response.data['id'])
        mock_delay.assert_called_once_with(str(treatment.id))

    # ─────────────────────────────────────────────────────
    # TESTE 3: Sem interação local → interactions vazio
    # ─────────────────────────────────────────────────────
    def test_create_without_local_interaction_returns_empty_list(self):
        """Sem interação local, `interactions` deve ser lista vazia."""
        with patch('apps.treatments.tasks.check_fallback_interactions_task.delay'):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, self._payload(self.med_a), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['interactions'], [])

    # ─────────────────────────────────────────────────────
    # TESTE 4: Tratamento sem princípio ativo não agenda fallback úteis
    # ─────────────────────────────────────────────────────
    def test_custom_medication_still_schedules_task(self):
        """Medicamento custom também agenda task (ela vai ser no-op)."""
        payload = {
            'profile': str(self.profile.id),
            'custom_medication_name': 'Chá Caseiro',
            'dosage_instruction': '1 xícara',
            'scheduling_mode': SchedulingMode.HORARIO_FIXO,
            'specific_times': ['08:00'],
            'start_datetime': timezone.now().isoformat(),
            'end_datetime': (timezone.now() + timezone.timedelta(days=1)).isoformat(),
        }
        with patch('apps.treatments.tasks.check_fallback_interactions_task.delay') as mock_delay:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_delay.assert_called_once()
