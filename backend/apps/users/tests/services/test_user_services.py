from django.test import TestCase
from apps.users.models import User, ConsentRecord, ConsentType
from apps.users.services.user_services import create_user_with_initial_consent, revoke_consent
from apps.users.selectors.user_selectors import has_active_consent

class UserServicesTestCase(TestCase):

    def test_create_user_with_initial_consent_success(self):
        """Testa a criação atômica de usuário + consentimentos iniciais de LGPD."""
        user = create_user_with_initial_consent(
            email="paciente.novo@vitaly.com",
            password="SenhaSegura123!",
            terms_version="v1.0",
            ip_address="200.100.50.25"
        )

        self.assertIsNotNone(user.id)
        self.assertEqual(user.email, "paciente.novo@vitaly.com")
        
        # Valida se os 2 consentimentos obrigatórios foram gravados
        consents = ConsentRecord.objects.filter(user=user)
        self.assertEqual(consents.count(), 2)
        
        # Valida via selector se a LGPD de saúde está ativa
        self.assertTrue(has_active_consent(user, ConsentType.DADOS_SENSIVEIS_SAUDE))

    def test_revoke_consent_success(self):
        """Testa o fluxo de revogação de consentimento."""
        user = create_user_with_initial_consent(
            email="paciente.revoga@vitaly.com",
            password="SenhaSegura123!",
            terms_version="v1.0"
        )

        # Revoga o consentimento de marketing/saúde
        revoked = revoke_consent(user, ConsentType.DADOS_SENSIVEIS_SAUDE)
        
        self.assertTrue(revoked)
        self.assertFalse(has_active_consent(user, ConsentType.DADOS_SENSIVEIS_SAUDE))