from django.test import TestCase
from django.utils import timezone
from apps.users.models import User, ConsentRecord, ConsentType
from apps.users.selectors.user_selectors import (
    get_user_by_id,
    get_user_by_email,
    has_active_consent,
    get_user_consent_history,
)


class UserSelectorsTestCase(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(email="selector.test@vitaly.com", password="password123")

    def test_get_user_by_id(self):
        """Testa a busca de usuário por ID e valida a restrição de is_active."""
        found_user = get_user_by_id(self.user.id)
        self.assertEqual(found_user, self.user)

        # Se o usuário for inativado, a função deve retornar None
        self.user.is_active = False
        self.user.save()
        self.assertIsNone(get_user_by_id(self.user.id))

    def test_get_user_by_email_case_insensitive(self):
        """Testa se a busca por e-mail ignora diferenças entre maiúsculas e minúsculas."""
        found_user = get_user_by_email("SELECTOR.TEST@VITALY.COM")
        self.assertEqual(found_user, self.user)

    def test_has_active_consent(self):
        """Testa a verificação de consentimentos ativos e inativos/revogados."""
        # Cria um consentimento ativo
        ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.TERMOS_DE_USO,
            terms_version="v1.0"
        )
        self.assertTrue(has_active_consent(self.user, ConsentType.TERMOS_DE_USO))
        self.assertFalse(has_active_consent(self.user, ConsentType.COMUNICACAO_MARKETING))

    def test_has_active_consent_returns_false_when_revoked(self):
        """Garante que um consentimento com data de revogação não seja considerado ativo."""
        ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.COMUNICACAO_MARKETING,
            terms_version="v1.0",
            revoked_at=timezone.now()
        )
        self.assertFalse(has_active_consent(self.user, ConsentType.COMUNICACAO_MARKETING))

    def test_get_user_consent_history_ordering(self):
        """Testa a recuperação do histórico de consentimentos ordenado pelo mais recente."""
        record1 = ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.TERMOS_DE_USO,
            terms_version="v1.0"
        )
        record2 = ConsentRecord.objects.create(
            user=self.user,
            consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
            terms_version="v1.0"
        )

        history = get_user_consent_history(self.user)
        self.assertEqual(history.count(), 2)
        # O histórico deve retornar em ordem decrescente de criação
        self.assertEqual(history[0], record2)
        self.assertEqual(history[1], record1)