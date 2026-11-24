from unittest.mock import patch

from celery.exceptions import Retry
from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import (
    EmergencyContact, SosEventsLog, SosNotification,
    TriggerSource, NotificationDeliveryStatus,
)
from apps.emergency.tasks import send_sos_sms_notification
from apps.emergency.services.emergency_services import trigger_sos_alert

User = get_user_model()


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

    @patch('apps.emergency.tasks.SmsService.send', return_value=(True, None))
    def test_send_sos_sms_notification_success(self, send):
        send_sos_sms_notification(str(self.notification.id))

        send.assert_called_once()
        self.assertIn('ALERTA SOS', send.call_args.args[1])
        self.assertIn('Test User', send.call_args.args[1])

        self.notification.refresh_from_db()
        self.assertEqual(
            self.notification.delivery_status,
            NotificationDeliveryStatus.ENTREGUE
        )

    @patch('apps.emergency.tasks.SmsService.send')
    def test_send_sos_sms_notification_no_contact(self, send):
        self.notification.emergency_contact = None
        self.notification.save()

        send_sos_sms_notification(str(self.notification.id))
        send.assert_not_called()
        self.notification.refresh_from_db()
        self.assertEqual(
            self.notification.delivery_status,
            NotificationDeliveryStatus.FALHOU
        )

    @patch.object(send_sos_sms_notification, 'retry', side_effect=Retry)
    @patch('apps.emergency.tasks.SmsService.send', return_value=(False, 'Falha simulada'))
    def test_failed_sms_is_saved_before_retry(self, send, retry):
        with self.assertRaises(Retry):
            send_sos_sms_notification(str(self.notification.id))

        send.assert_called_once()
        retry.assert_called_once()
        self.notification.refresh_from_db()
        self.assertEqual(self.notification.delivery_status, NotificationDeliveryStatus.FALHOU)
        self.assertEqual(self.notification.error_message, 'Falha simulada')
        self.assertEqual(self.notification.retry_count, 1)

    @patch('apps.emergency.services.emergency_services.dispatch_sos_notifications.delay')
    def test_trigger_sos_enqueues_notifications(self, dispatch):
        with self.captureOnCommitCallbacks(execute=True):
            event = trigger_sos_alert(
                profile=self.profile,
                trigger_source=TriggerSource.APP_BUTTON,
            )
        dispatch.assert_called_once_with(str(event.id))
        self.assertEqual(event.notifications.count(), 1)
