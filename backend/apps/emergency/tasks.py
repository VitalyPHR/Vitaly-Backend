import logging
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from apps.emergency.models import (
    SosNotification,
    NotificationDeliveryStatus,
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sos_email_notification(self, notification_id):
    """
    Envia email de alerta SOS para um contato de emergência específico.
    Atualiza o status da notificação (ENVIADO, ENTREGUE, FALHOU).
    """
    try:
        notification = SosNotification.objects.select_related(
            'emergency_contact', 'sos_event', 'sos_event__profile'
        ).get(id=notification_id)
    except SosNotification.DoesNotExist:
        logger.warning(f"Notificação {notification_id} não encontrada.")
        return

    contact = notification.emergency_contact
    if not contact or not contact.phone_number:
        notification.delivery_status = NotificationDeliveryStatus.FALHOU
        notification.error_message = "Contato inválido ou sem telefone."
        notification.last_attempt_at = timezone.now()
        notification.save(update_fields=['delivery_status', 'error_message', 'last_attempt_at'])
        return

    sos_event = notification.sos_event
    profile = sos_event.profile

    # Monta a mensagem
    location_url = ""
    if sos_event.latitude and sos_event.longitude:
        location_url = (
            f"\n📍 Localização: https://maps.google.com/?q={sos_event.latitude},{sos_event.longitude}"
        )

    subject = f"🚨 ALERTA SOS - {profile.full_name}"
    message = f"""
Olá, {contact.contact_name}!

🚨 ALERTA DE EMERGÊNCIA 🚨

{profile.full_name} acionou o botão de emergência no Vitaly.

📅 Data/Hora: {sos_event.event_datetime.strftime('%d/%m/%Y às %H:%M')}
🔔 Origem: {sos_event.get_trigger_source_display()}
{location_url}

Por favor, entre em contato imediatamente ou acione os serviços de emergência (SAMU 192).

Esta é uma mensagem automática do Vitaly - Health Track.
"""

    try:
        recipient_email = profile.owner_user.email
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
        )

        notification.delivery_status = NotificationDeliveryStatus.ENTREGUE
        notification.last_attempt_at = timezone.now()
        notification.error_message = None
        notification.save(update_fields=['delivery_status', 'last_attempt_at', 'error_message'])
        logger.info(f"SOS email enviado para {recipient_email} (notif {notification_id})")

    except Exception as exc:
        notification.retry_count = (notification.retry_count or 0) + 1
        notification.last_attempt_at = timezone.now()
        notification.error_message = str(exc)[:500]
        notification.delivery_status = NotificationDeliveryStatus.FALHOU
        notification.save(update_fields=[
            'retry_count', 'last_attempt_at', 'error_message', 'delivery_status',
        ])
        raise self.retry(exc=exc)


@shared_task
def send_sos_push_notification(notification_id):
    """
    Placeholder para notificação push (Firebase Cloud Messaging).
    Será implementado quando o app mobile estiver pronto.
    """
    logger.info(f"[PLACEHOLDER] Push notification para notif {notification_id}")
    # TODO: Integrar com Firebase Cloud Messaging
    pass


@shared_task
def send_sos_sms_notification(notification_id):
    """
    Placeholder para SMS (Twilio / Zenvia).
    Será implementado quando tivermos conta configurada.
    """
    logger.info(f"[PLACEHOLDER] SMS notification para notif {notification_id}")
    # TODO: Integrar com Twilio
    # from twilio.rest import Client
    # client = Client(settings.TWILIO_SID, settings.TWILIO_TOKEN)
    # client.messages.create(to=..., from_=..., body=...)
    pass


@shared_task
def dispatch_sos_notifications(sos_event_id):
    """
    Dispara todas as notificações para os contatos de um evento SOS.
    Chamada após a criação do evento.
    """
    from apps.emergency.models import SosEventsLog

    try:
        event = SosEventsLog.objects.get(id=sos_event_id)
    except SosEventsLog.DoesNotExist:
        return

    notifications = event.notifications.select_related('emergency_contact').all()
    for notification in notifications:
        # Enfileira email + push
        send_sos_email_notification.delay(str(notification.id))
        send_sos_push_notification.delay(str(notification.id))
        # SMS fica desabilitado por enquanto
        # send_sos_sms_notification.delay(str(notification.id))

    logger.info(f"Disparadas {notifications.count()} notificações para SOS {sos_event_id}")