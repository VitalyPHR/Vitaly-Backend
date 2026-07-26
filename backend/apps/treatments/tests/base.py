import datetime
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.records.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import MedicationsCatalog


User = get_user_model()


class BaseTreatmentsTestCase(TestCase):
    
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