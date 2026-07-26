import datetime
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.records.models import Profile, ProfileTypes, GenderBiologic


User = get_user_model()


class BaseSharingTestCase(TestCase):
    
    def setUp(self):
            """Configura a infraestrutura de dados para os testes de compartilhamento."""
            # Criação do Usuário Dono e do Perfil associado
            self.user = User.objects.create_user(email="dono.link@vitaly.com", password="password123")
            self.profile = Profile.objects.create(
                owner_user=self.user,
                profile_type=ProfileTypes.TITULAR,
                full_name="Roberto Marinho",
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(1975, 6, 20)
            )