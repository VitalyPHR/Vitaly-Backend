import datetime
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

# Importações das apps do ecossistema
from apps.records.models import Profile, ProfileTypes, GenderBiologic, MedicalDocument, DocumentTypes
from .models import AiOcrResult, StatusOcrResults, AiAssistantChat

User = get_user_model()

class IaModelsTestCase(TestCase):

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
            storage_url="https://storage.googleapis.com/vitaly/exame.pdf",
            content_hash=b"hash_de_exemplo_ia_123" # Campo binário exige bytes
        )

    ## --- Testes do Modelo AiOcrResult ---

    def test_ai_ocr_result_creation_and_defaults(self):
        """Testa se o resultado do OCR é salvo com os defaults e JSON corretos."""
        # Dados simulados extraídos pela IA
        mock_json_data = {
            "paciente": "Dr. Lucas Rezende",
            "data_exame": "2026-07-15",
            "indicadores": {
                "hemacias": "4.8M",
                "leucocitos": "6500"
            }
        }

        ocr_result = AiOcrResult.objects.create(
            document=self.document,
            raw_text_extracted="Texto bruto extraído do PDF por OCR...",
            structured_json=mock_json_data
        )

        # Validações
        self.assertIsNotNone(ocr_result.id)
        self.assertEqual(ocr_result.status, StatusOcrResults.PENDENTE_REVISAO_HUMANA)
        self.assertEqual(ocr_result.structured_json["indicadores"]["hemacias"], "4.8M")
        self.assertIsNotNone(ocr_result.processed_at)

    def test_ai_ocr_result_review_flow_and_set_null(self):
        """Testa o fluxo de aprovação humana e a integridade caso o usuário seja excluído."""
        ocr_result = AiOcrResult.objects.create(
            document=self.document,
            raw_text_extracted="Texto...",
            structured_json={"status": "ok"}
        )

        # Simula a revisão humana
        ocr_result.status = StatusOcrResults.APROVADO
        ocr_result.reviewed_by_user = self.user
        ocr_result.reviewed_at = timezone.now()
        ocr_result.save()

        ocr_result.refresh_from_db()
        self.assertEqual(ocr_result.status, StatusOcrResults.APROVADO)
        self.assertEqual(ocr_result.reviewed_by_user, self.user)

        # Cria um usuário temporário para testar o on_delete=models.SET_NULL
        temp_user = User.objects.create_user(email="temp@vitaly.com", password="password123")
        ocr_result.reviewed_by_user = temp_user
        ocr_result.save()

        # Excluir o usuário não deve deletar o registro de IA, apenas setar o campo como None
        temp_user.delete()
        ocr_result.refresh_from_db()
        self.assertIsNull = self.assertIsNone(ocr_result.reviewed_by_user)

    ## --- Testes do Modelo AiAssistantChat ---

    def test_ai_assistant_chat_history(self):
        """Testa se o histórico de conversas do chat guarda a estrutura JSONB perfeitamente."""
        # Histórico simulado de mensagens
        mock_chat_history = [
            {"role": "user", "content": "Quais vacinas tomei recentemente?", "timestamp": "2026-07-19T00:00:00Z"},
            {"role": "assistant", "content": "Você tomou a Pfizer Bivalente.", "timestamp": "2026-07-19T00:00:02Z"}
        ]

        chat = AiAssistantChat.objects.create(
            profile=self.profile,
            session_title="Dúvida sobre Vacinas",
            chat_history=mock_chat_history
        )

        self.assertIsNotNone(chat.id)
        self.assertEqual(chat.session_title, "Dúvida sobre Vacinas")
        
        # Garante que conseguimos ler listas e dicionários de dentro do JSONField
        self.assertEqual(len(chat.chat_history), 2)
        self.assertEqual(chat.chat_history[1]["role"], "assistant")
        self.assertIsNotNone(chat.created_at)
        self.assertIsNotNone(chat.updated_at)