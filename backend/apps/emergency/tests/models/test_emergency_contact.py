from ..base import BaseEmergencyTestCase
from apps.emergency.models import (
    EmergencyContact,
)


class EmergencyContactModelTest(BaseEmergencyTestCase):
    
    def test_emergency_contact_creation_and_defaults(self):
            """Testa a criação de contatos de emergência e sua ordem de prioridade padrão."""
            contact = EmergencyContact.objects.create(
                profile=self.profile_titular,
                contact_name="Maria Mãe",
                phone_number="+5511999999999",
                relationship="Mãe"
            )
            self.assertIsNotNone(contact.id)
            self.assertEqual(contact.priority_order, 1) # Valida o valor default do modelo