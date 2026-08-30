from ..base import BaseAiTestCase
from apps.ai.models import (
    AiOcrResult, StatusOcrResults
)
from django.utils import timezone
from django.contrib.auth import get_user_model

User = get_user_model()

class AiOcrResultModelTest(BaseAiTestCase):
      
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
        temp_user.hard_delete()
        ocr_result.refresh_from_db()
        self.assertIsNull = self.assertIsNone(ocr_result.reviewed_by_user)