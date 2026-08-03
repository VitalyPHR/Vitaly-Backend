from unittest.mock import Mock
from django.contrib.auth import get_user_model
from apps.ai.tests.base import BaseAiTestCase
from apps.ai.models import AiAssistantChat, AiOcrResult, StatusOcrResults
from apps.ai.permissions import IsAiAssistantOwnerOrCaregiver
from apps.records.models import CaregiverLink, StatusCaregiver

User = get_user_model()


class AiPermissionsTestCase(BaseAiTestCase):

    def setUp(self):
        super().setUp()
        self.permission = IsAiAssistantOwnerOrCaregiver()
        self.other_user = User.objects.create_user(email="estranho@vitaly.com", password="password123")
        self.caregiver_user = User.objects.create_user(email="cuidador@vitaly.com", password="password123")

        # Chat de IA de teste
        self.chat = AiAssistantChat.objects.create(
            profile=self.profile,
            session_title="Dúvidas sobre Exame",
            chat_history=[{"role": "user", "content": "Como está meu hemograma?"}]
        )

        # Resultado de OCR de teste
        self.ocr_result = AiOcrResult.objects.create(
            document=self.document,
            raw_text_extracted="Texto extraído do exame...",
            structured_json={"hemacias": "4.8M"},
            status=StatusOcrResults.PENDENTE_REVISAO_HUMANA
        )

    def test_owner_has_permission(self):
        """O titular do perfil possui permissão sobre o chat e o resultado de OCR."""
        request = Mock()
        request.user = self.user

        self.assertTrue(self.permission.has_object_permission(request, None, self.chat))
        self.assertTrue(self.permission.has_object_permission(request, None, self.ocr_result))

    def test_active_caregiver_has_permission(self):
        """Um cuidador com vínculo ATIVO possui permissão sobre o chat e OCR do dependente."""
        CaregiverLink.objects.create(
            dependent_profile=self.profile,
            caregiver_user=self.caregiver_user,
            status=StatusCaregiver.ATIVO
        )

        request = Mock()
        request.user = self.caregiver_user

        self.assertTrue(self.permission.has_object_permission(request, None, self.chat))
        self.assertTrue(self.permission.has_object_permission(request, None, self.ocr_result))

    def test_pending_caregiver_denied_permission(self):
        """Um cuidador com vínculo PENDENTE não deve ter acesso."""
        CaregiverLink.objects.create(
            dependent_profile=self.profile,
            caregiver_user=self.caregiver_user,
            status=StatusCaregiver.PENDENTE
        )

        request = Mock()
        request.user = self.caregiver_user

        self.assertFalse(self.permission.has_object_permission(request, None, self.chat))
        self.assertFalse(self.permission.has_object_permission(request, None, self.ocr_result))

    def test_unauthorized_user_denied_permission(self):
        """Usuário sem vínculo com o perfil tem o acesso negado."""
        request = Mock()
        request.user = self.other_user

        self.assertFalse(self.permission.has_object_permission(request, None, self.chat))
        self.assertFalse(self.permission.has_object_permission(request, None, self.ocr_result))

    def test_unauthenticated_user_denied(self):
        """Usuários não autenticados têm o acesso negado."""
        request = Mock()
        request.user = Mock(is_authenticated=False)

        self.assertFalse(self.permission.has_object_permission(request, None, self.chat))
        self.assertFalse(self.permission.has_object_permission(request, None, self.ocr_result))