import datetime
from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.records.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import MedicalDocument, DocumentTypes


User = get_user_model()


class BaseAiTestCase(TestCase):
    def setUp(self):
            """Configura os dados necessários para os testes da IA."""
            # 1. Criação de Usuário e Perfil base
            self.user = User.objects.create_user(email="medico@vitaly.com", password="password123")
            self.profile = Profile.objects.create(
                owner_user=self.user,
                profile_type=ProfileTypes.TITULAR,
                full_name="Dr. Lucas Rezende",
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(1980, 8, 15)
            )
            
            # 2. Criação do Documento Médico (Obrigatório para o resultado do OCR)
            self.document = MedicalDocument.objects.create(
                profile=self.profile,
                uploaded_by_user=self.user,
                document_type=DocumentTypes.EXAME_LABORATORIAL,
                title="Hemograma Completo",
                file="https://storage.googleapis.com/vitaly/exame.pdf",
                content_hash=b"hash_de_exemplo_ia_123" # Campo binário exige bytes
            )