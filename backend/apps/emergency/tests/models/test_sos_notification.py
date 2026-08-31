from ..base import BaseEmergencyTestCase
from apps.emergency.models import (
    SosNotification, NotificationDeliveryStatus, EmergencyContact, SosEventsLog, TriggerSource,)


class SosNotificationTest(BaseEmergencyTestCase):
    
    def test_sos_notification_delivery_and_contact_set_null(self):
            """Testa o envio de notificações e garante a persistência do log caso o contato seja apagado."""
            # Massa de dados mínima
            contact = EmergencyContact.objects.create(profile=self.profile_titular, contact_name="Pai", phone_number="123")
            sos_event = SosEventsLog.objects.create(profile=self.profile_titular, trigger_source=TriggerSource.APP_BUTTON)
            
            # Cria a notificação de SOS vinculada ao contato
            notification = SosNotification.objects.create(
                sos_event=sos_event,
                emergency_contact=contact
            )
            self.assertEqual(notification.delivery_status, NotificationDeliveryStatus.ENVIADO)
    
            # Se o contato de emergência for deletado do perfil, o log de notificação SOS enviado deve continuar existindo
            contact.hard_delete()
            notification.refresh_from_db()
            self.assertIsNone(notification.emergency_contact)
            self.assertEqual(notification.sos_event, sos_event)