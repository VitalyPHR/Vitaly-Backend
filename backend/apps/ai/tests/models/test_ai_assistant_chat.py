from ..base import BaseAiTestCase
from apps.ai.models import (
    AiAssistantChat,
)


class AiAssistantChatModelTest(BaseAiTestCase):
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