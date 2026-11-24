from ..base import BaseTreatmentsTestCase
from apps.treatments.models import TreatmentSchedule, StatusTreatmentSchedules, Treatment
from django.utils import timezone
from datetime import timedelta, datetime
from django.test import TestCase
from apps.users.models import User, Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import Treatment, TreatmentSchedule, SchedulingMode


class TreatmentsScheduleTestCase(BaseTreatmentsTestCase):
    
    def test_treatment_schedule_flow(self):
        """Testa o ciclo de vida do agendamento de uma dose."""
        # Cria o tratamento base
        treatment = Treatment.objects.create(
            profile=self.profile,
            medication=self.med_b,
            dosage_instruction="1 comprimido ao dia",
            start_datetime=timezone.now()
        )

        # Cria um agendamento pendente para esse tratamento
        schedule = TreatmentSchedule.objects.create(
            treatment=treatment,
            scheduled_datetime=timezone.now() + timedelta(hours=2),
            status=StatusTreatmentSchedules.PENDENTE
        )
        self.assertEqual(schedule.status, StatusTreatmentSchedules.PENDENTE)
        self.assertFalse(schedule.treatment.is_prn) # Valida o valor default do treatment associado

        # Simula o paciente tomando o medicamento
        schedule.status = StatusTreatmentSchedules.TOMADO
        schedule.taken_datetime = timezone.now()
        schedule.administered_by_user = self.user
        schedule.save()

        # Atualiza a instância vinda do banco e valida
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, StatusTreatmentSchedules.TOMADO)
        self.assertEqual(schedule.administered_by_user, self.user)


class TreatmentScheduleGenerationTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )

    def test_horario_fixo_generation(self):
        """Testa geração de schedules para modo HORARIO_FIXO."""
        start = timezone.localtime(timezone.now()).replace(hour=8, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=2)
        treatment = Treatment.objects.create(
            profile=self.profile,
            dosage_instruction='1 comprimido',
            scheduling_mode=SchedulingMode.HORARIO_FIXO,
            specific_times=['08:00', '20:00'],
            start_datetime=start,
            end_datetime=end,
        )
        treatment.generate_schedules()
        schedules = treatment.schedules.all()
        # 3 dias * 2 horários = 6 doses
        self.assertEqual(schedules.count(), 5)
        # Verifica horários
        times = {timezone.localtime(sched.scheduled_datetime).time() for sched in schedules}
        self.assertIn(datetime.strptime('08:00', '%H:%M').time(), times)
        self.assertIn(datetime.strptime('20:00', '%H:%M').time(), times)

    def test_apartir_ultima_dose_generation(self):
        """Testa geração de schedules para modo A_PARTIR_ULTIMA_DOSE."""
        start = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=24)
        treatment = Treatment.objects.create(
            profile=self.profile,
            dosage_instruction='1 comprimido',
            scheduling_mode=SchedulingMode.A_PARTIR_ULTIMA_DOSE,
            interval_minutes=480,  # 8/8h
            start_datetime=start,
            end_datetime=end,
        )
        treatment.generate_schedules()
        schedules = treatment.schedules.all()
        # 24 horas / 8h = 3 doses (08:00, 16:00, 24:00 = dia seguinte 00:00)
        # Mas como end = start+24h, o último schedule é start+24h
        self.assertEqual(schedules.count(), 3)
        # Verifica os horários
        expected_times = [
            start,
            start + timedelta(hours=8),
            start + timedelta(hours=16),
        ]
        for i, sched in enumerate(schedules.order_by('scheduled_datetime')):
            self.assertEqual(sched.scheduled_datetime, expected_times[i])
