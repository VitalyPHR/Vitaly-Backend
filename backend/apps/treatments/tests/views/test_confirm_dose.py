from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import Treatment, TreatmentSchedule, StatusTreatmentSchedules, SchedulingMode
from django.utils import timezone
from datetime import timedelta

User = get_user_model()


class ConfirmDoseTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.client.force_authenticate(user=self.user)

        # Cria um tratamento
        start = timezone.now() + timedelta(minutes=30) 
        self.treatment = Treatment.objects.create(
            profile=self.profile,
            dosage_instruction='1 comprimido',
            scheduling_mode=SchedulingMode.A_PARTIR_ULTIMA_DOSE,
            interval_minutes=480,
            start_datetime=start,
            end_datetime=start + timedelta(days=1),
            inventory_total_units=10,
            inventory_remaining_units=10,
            units_per_dose=1,
            tolerance_window_minutes=120,
            status='ATIVO'
        )
        # Gera schedules
        self.treatment.generate_schedules()
        self.schedule = self.treatment.schedules.first()
        self.url = reverse('confirm-dose', kwargs={'treatment_id': str(self.treatment.id)})

    def test_confirm_dose_success(self):
        """Confirma dose com sucesso."""
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, StatusTreatmentSchedules.TOMADO)
        self.assertIsNotNone(self.schedule.taken_datetime)
        self.assertEqual(self.schedule.administered_by_user, self.user)
        self.treatment.refresh_from_db()
        self.assertEqual(self.treatment.inventory_remaining_units, 9)

    def test_confirm_dose_out_of_tolerance(self):
        """Confirma dose fora da janela de tolerância."""
        # Ajusta o scheduled_datetime para mais de 120 min atrás
        self.schedule.scheduled_datetime = timezone.now() - timedelta(hours=3)
        self.schedule.save()
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('janela de tolerância', str(response.data))
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, StatusTreatmentSchedules.FALHADO)

    def test_confirm_dose_insufficient_stock(self):
        """Confirma dose com estoque insuficiente."""
        self.treatment.inventory_remaining_units = 0
        self.treatment.save()
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('insuficiente', str(response.data))

    def test_confirm_dose_already_taken(self):
        """Confirma dose já tomada."""
        self.schedule.status = StatusTreatmentSchedules.TOMADO
        self.schedule.save()
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('já foi', str(response.data))

    def test_confirm_dose_unauthorized(self):
        """Usuário sem permissão não pode confirmar."""
        other_user = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other_user)
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    

    def test_confirm_dose_low_stock_warning(self):
        """Confirma dose e verifica se aviso de estoque baixo é retornado."""
        self.treatment.inventory_remaining_units = 4
        self.treatment.inventory_alert_threshold = 3
        self.treatment.save()
        payload = {'schedule_id': str(self.schedule.id)}
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('warning', response.data)
        self.assertIn('Estoque baixo', response.data['warning'])
        self.treatment.refresh_from_db()
        self.assertEqual(self.treatment.inventory_remaining_units, 3)
        self.assertIn('3 unidades', response.data['warning'])

    
    def test_stock_endpoint(self):
        """Testa o endpoint de consulta de estoque."""
        url = reverse('treatment-stock', kwargs={'id': str(self.treatment.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['inventory_remaining_units'], 10)
        self.assertEqual(response.data['stock_status'], 'estoque_ok')


class ConcurrentDoseConfirmationTest(TransactionTestCase):
    def test_same_dose_is_counted_once(self):
        owner = User.objects.create_user(email='concurrent-dose@example.invalid')
        profile = Profile.objects.create(
            owner_user=owner, profile_type=ProfileTypes.TITULAR,
            full_name='Perfil fictício', gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        treatment = Treatment.objects.create(
            profile=profile, custom_medication_name='Medicamento fictício',
            dosage_instruction='Teste', start_datetime=timezone.now(),
            inventory_total_units=2, inventory_remaining_units=2, units_per_dose=1,
        )
        dose = TreatmentSchedule.objects.create(
            treatment=treatment, scheduled_datetime=timezone.now(),
        )
        url = reverse('confirm-dose', args=[treatment.pk])
        start = Barrier(2)

        def confirm():
            try:
                client = APIClient()
                client.force_authenticate(user=owner)
                start.wait(timeout=10)
                return client.post(url, {'schedule_id': str(dose.pk)}, format='json').status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(confirm) for _ in range(2)]
            self.assertEqual(sorted(request.result(timeout=15) for request in requests), [200, 400])

        treatment.refresh_from_db()
        dose.refresh_from_db()
        self.assertEqual(treatment.inventory_remaining_units, 1)
        self.assertEqual(dose.status, StatusTreatmentSchedules.TOMADO)
