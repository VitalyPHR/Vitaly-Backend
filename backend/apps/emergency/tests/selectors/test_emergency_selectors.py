from apps.emergency.tests.base import BaseEmergencyTestCase
from apps.emergency.models import EmergencyProfile, EmergencyContact, SosEventsLog, TriggerSource
from apps.emergency.selectors.emergency_profile_selector import get_emergency_profile_by_token
from apps.emergency.selectors.emergency_contact_selector import get_profile_emergency_contacts
from apps.emergency.selectors.sos_events_log_selector import get_active_sos_events

class EmergencySelectorsTestCase(BaseEmergencyTestCase):

    def test_get_emergency_profile_by_token(self):
        """Testa a busca de perfil de emergência pelo token público."""
        ep = EmergencyProfile.objects.create(
            profile=self.profile_titular,
            public_token="token_qr_abc_123"
        )

        found = get_emergency_profile_by_token("token_qr_abc_123")
        self.assertEqual(found, ep)
        self.assertEqual(found.profile, self.profile_titular)

    def test_get_profile_emergency_contacts_ordering(self):
        """Testa a ordenação dos contatos de emergência pelo priority_order."""
        contact2 = EmergencyContact.objects.create(
            profile=self.profile_titular, contact_name="Contato 2", phone_number="222", priority_order=2
        )
        contact1 = EmergencyContact.objects.create(
            profile=self.profile_titular, contact_name="Contato 1", phone_number="111", priority_order=1
        )

        contacts = get_profile_emergency_contacts(self.profile_titular)
        self.assertEqual(contacts[0], contact1)
        self.assertEqual(contacts[1], contact2)

    def test_get_active_sos_events(self):
        """Testa a filtragem apenas de eventos SOS que continuam ativos."""
        sos = SosEventsLog.objects.create(
            profile=self.profile_titular,
            trigger_source=TriggerSource.APP_BUTTON
        )

        active_events = get_active_sos_events(self.profile_titular)
        self.assertEqual(active_events.count(), 1)
        self.assertEqual(active_events[0], sos)