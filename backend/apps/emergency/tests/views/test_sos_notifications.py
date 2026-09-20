from django.test import TestCase, override_settings
from django.core import mail
from django.contrib.auth import get_user_model
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import (
    EmergencyContact, SosEventsLog, SosNotification,
    StatusSosEvents, TriggerSource, NotificationDeliveryStatus,
)
from apps.emergency.tasks import send_sos_email_notification
from apps.emergency.services.emergency_services import trigger_sos_alert

User = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SosNotificationTasksTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='owner@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.contact = EmergencyContact.objects.create(
            profile=self.profile,
            contact_name='Maria',
            phone_number='+5511999999999'
        )
        self.event = SosEventsLog.objects.create(
            profile=self.profile,
            trigger_source=TriggerSource.APP_BUTTON,
        )
        self.notification = SosNotification.objects.create(
            sos_event=self.event,
            emergency_contact=self.contact,
        )

    def test_send_sos_email_notification_success(self):
        """Testa envio do email de SOS com sucesso."""
        send_sos_email_notification(str(self.notification.id))

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('ALERTA SOS', mail.outbox[0].subject)
        self.assertIn('Test User', mail.outbox[0].body)
        self.assertIn('Maria', mail.outbox[0].body)

        self.notification.refresh_from_db()
        self.assertEqual(
            self.notification.delivery_status,
            NotificationDeliveryStatus.ENTREGUE
        )

    def test_send_sos_email_notification_no_contact(self):
        """Testa quando a notificação não tem contato válido."""
        self.notification.emergency_contact = None
        self.notification.save()

        send_sos_email_notification(str(self.notification.id))
        self.assertEqual(len(mail.outbox), 0)
        self.notification.refresh_from_db()
        self.assertEqual(
            self.notification.delivery_status,
            NotificationDeliveryStatus.FALHOU
        )

    def test_trigger_sos_enqueues_notifications(self):
        """Testa se o trigger enfileira as notificações."""
        # Evita execução real das tasks no teste (mockamos com CELERY_TASK_ALWAYS_EAGER=True)
        with override_settings(CELERY_TASK_ALWAYS_EAGER=True):
            event = trigger_sos_alert(
                profile=self.profile,
                trigger_source=TriggerSource.APP_BUTTON,
            )
        # Como o Celery está em modo eager, as tasks rodam sincronamente
        self.assertEqual(event.notifications.count(), 1)