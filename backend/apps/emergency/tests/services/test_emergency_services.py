from decimal import Decimal
from apps.emergency.tests.base import BaseEmergencyTestCase
from apps.emergency.models import EmergencyContact, SosNotification, StatusSosEvents, TriggerSource
from apps.emergency.services.emergency_services import (
    create_or_update_emergency_profile,
    trigger_sos_alert,
    resolve_sos_alert,
)


class EmergencyServicesTestCase(BaseEmergencyTestCase):

    def test_create_or_update_emergency_profile_auto_generates_token(self):
        """Testa a geração automática de token público ao criar a ficha de emergência."""
        ep = create_or_update_emergency_profile(
            profile=self.profile_titular,
            blood_type="O+",
            is_organ_donor=True
        )

        self.assertIsNotNone(ep.public_token)
        self.assertEqual(ep.blood_type, "O+")
        self.assertTrue(ep.is_organ_donor)

    def test_trigger_sos_alert_creates_notifications_for_contacts(self):
        """Testa se o disparo de SOS gera automaticamente notificações para os contatos cadastrados."""
        # Cadastra 2 contatos de emergência
        EmergencyContact.objects.create(profile=self.profile_titular, contact_name="Pai", phone_number="111")
        EmergencyContact.objects.create(profile=self.profile_titular, contact_name="Mãe", phone_number="222")

        # Dispara o alerta de SOS
        sos_event = trigger_sos_alert(
            profile=self.profile_titular,
            trigger_source=TriggerSource.APP_BUTTON,
            latitude=Decimal("-23.550520"),
            longitude=Decimal("-46.633308")
        )

        self.assertEqual(sos_event.status, StatusSosEvents.ALERTA_DISPARADO)

        # Valida se 2 notificações foram geradas atomicamente
        notifications = SosNotification.objects.filter(sos_event=sos_event)
        self.assertEqual(notifications.count(), 2)

    def test_resolve_sos_alert(self):
        """Testa a resolução de um alerta SOS."""
        sos_event = trigger_sos_alert(profile=self.profile_titular, trigger_source=TriggerSource.APP_BUTTON)
        
        resolved_sos = resolve_sos_alert(
            sos_event=sos_event,
            resolved_by_user=self.user_titular,
            new_status=StatusSosEvents.RESOLVIDO
        )

        self.assertEqual(resolved_sos.status, StatusSosEvents.RESOLVIDO)
        self.assertEqual(resolved_sos.resolved_by_user, self.user_titular)
        self.assertIsNotNone(resolved_sos.resolved_at)