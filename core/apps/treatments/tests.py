import datetime
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.utils import timezone

# Importações cruzadas das outras apps do seu ecossistema Vitaly
from apps.records.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import (
    MedicationsCatalog, MedicationInteraction, InteractionSeverity,
    Treatment, StatusTreatments, SchedulingMode,
    TreatmentSchedule, StatusTreatmentSchedules
)

User = get_user_model()

class TreatmentsModelsTestCase(TestCase):

    def setUp(self):
        """Configura os dados base para a suite de testes de tratamentos."""
        # 1. Criação de Usuário e Perfil (Necessário para o Treatment)
        self.user = User.objects.create_user(email="paciente@vitaly.com", password="password123")
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name="Carlos Alberto",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(1985, 4, 12)
        )

        # 2. Criação de Medicamentos no Catálogo
        self.med_a = MedicationsCatalog.objects.create(
            commercial_name="Ibuprofeno 600mg",
            active_principle="Ibuprofeno",
            package_insert_text="Bula simplificada do Ibuprofeno..."
        )
        self.med_b = MedicationsCatalog.objects.create(
            commercial_name="Paracetamol 750mg",
            active_principle="Paracetamol",
            package_insert_text="Bula simplificada do Paracetamol..."
        )

    ## --- Testes de MedicationsCatalog e Interações ---

    def test_medication_catalog_creation(self):
        """Testa se o medicamento é catalogado corretamente."""
        self.assertEqual(self.med_a.commercial_name, "Ibuprofeno 600mg")
        self.assertIsNotNone(self.med_a.id)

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

    ## --- Testes de Treatment (Tratamentos) ---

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

    ## --- Testes de TreatmentSchedule (Agendamentos / Tomadas) ---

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
            scheduled_datetime=timezone.now() + datetime.timedelta(hours=2),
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