from unittest.mock import patch

from celery.exceptions import Retry
from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import (
    EmergencyContact, SosEventsLog, SosNotification,
    TriggerSource, NotificationDeliveryStatus,
)
from apps.sharing.models import AccessAuditLog
from apps.emergency.tasks import send_sos_sms_notification, send_sos_whatsapp_notification

User = get_user_model()


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class SosLogTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user, profile_type=ProfileTypes.TITULAR,
            full_name='Test User', gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.client.force_authenticate(user=self.user)

    def test_trigger_creates_audit_log(self):
        """O SOS deve gerar um log de auditoria."""
        self.client.post(reverse('sos-trigger'), {
            'profile_id': str(self.profile.id),
            'trigger_source': 'APP_BUTTON',
        }, format='json')

        log = AccessAuditLog.objects.filter(
            resource_type='SOS_EVENT',
            acting_user=self.user,
        ).first()
        self.assertIsNotNone(log)

    def test_notifications_report_endpoint(self):
        """Relatório de notificações deve listar todos os contatos."""
        EmergencyContact.objects.create(
            profile=self.profile, contact_name='Maria',
            phone_number='+5511999999999'
        )
        EmergencyContact.objects.create(
            profile=self.profile, contact_name='João',
            phone_number='+5511988888888'
        )
        trigger = self.client.post(reverse('sos-trigger'), {
            'profile_id': str(self.profile.id),
            'trigger_source': 'APP_BUTTON',
        }, format='json')
        event_id = trigger.data['id']

        url = reverse('sos-event-notifications-report', kwargs={'id': event_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['summary']['total'], 2)
        self.assertEqual(len(response.data['notifications']), 2)

    def test_notification_retry_count_increments_on_failure(self):
        contact = EmergencyContact.objects.create(
            profile=self.profile, contact_name='Maria',
            phone_number='+5511999999999'
        )
        event = SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON,
        )
        notification = SosNotification.objects.create(
            sos_event=event, emergency_contact=contact,
        )

        for attempt, (service, task) in enumerate((
            ('SmsService', send_sos_sms_notification),
            ('WhatsAppService', send_sos_whatsapp_notification),
        ), start=1):
            with self.subTest(service=service):
                with patch(f'apps.emergency.tasks.{service}.send', return_value=(False, 'Sem conexão')):
                    with patch.object(task, 'retry', side_effect=Retry):
                        with self.assertRaises(Retry):
                            task(str(notification.id))

                notification.refresh_from_db()
                self.assertEqual(notification.retry_count, attempt)
                self.assertEqual(notification.delivery_status, NotificationDeliveryStatus.FALHOU)
                self.assertEqual(notification.error_message, 'Sem conexão')
                self.assertIsNotNone(notification.last_attempt_at)
