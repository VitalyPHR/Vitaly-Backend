import logging

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.emergency.models import (
    SosNotification,
    NotificationDeliveryStatus,
)
from apps.emergency.services import (
    WhatsAppService,
    SmsService,
    PushService,
    normalize_phone_br,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# WhatsApp
# ─────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sos_whatsapp_notification(self, notification_id: str):
    try:
        notif = SosNotification.objects.select_related(
            'emergency_contact', 'sos_event', 'sos_event__profile'
        ).get(id=notification_id)
    except SosNotification.DoesNotExist:
        logger.warning(f'[WhatsApp] Notificação {notification_id} não encontrada.')
        return

    contact = notif.emergency_contact
    event = notif.sos_event
    profile = event.profile

    if not contact or not contact.phone_number:
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = 'Contato sem telefone.'
        notif.last_attempt_at = timezone.now()
        notif.save(update_fields=['delivery_status', 'error_message', 'last_attempt_at'])
        return

    phone = normalize_phone_br(contact.phone_number)
    if not phone:
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = 'Telefone inválido.'
        notif.last_attempt_at = timezone.now()
        notif.save(update_fields=['delivery_status', 'error_message', 'last_attempt_at'])
        return

    location = ''
    if event.latitude and event.longitude:
        location = (
            f'\n📍 https://maps.google.com/?q={event.latitude},{event.longitude}'
        )

    body = (
        f'🚨 *ALERTA SOS* — {profile.full_name}\n\n'
        f'{contact.contact_name}, {profile.full_name} acionou o botão de emergência.\n'
        f'🕒 {event.event_datetime.strftime("%d/%m/%Y %H:%M")}\n'
        f'{location}\n\n'
        f'Entre em contato imediatamente ou ligue 192 (SAMU).'
    )

    ok, error = WhatsAppService.send(phone, body)

    notif.last_attempt_at = timezone.now()
    if ok:
        notif.delivery_status = NotificationDeliveryStatus.ENTREGUE
        notif.error_message = None
    else:
        notif.retry_count = (notif.retry_count or 0) + 1
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = (error or 'Erro desconhecido')[:500]

    notif.save(update_fields=[
        'delivery_status', 'last_attempt_at', 'error_message', 'retry_count',
    ])
    if not ok and self.request.retries < self.max_retries:
        raise self.retry(exc=Exception(error or 'Erro WhatsApp'))


# ─────────────────────────────────────────────────────────────
# SMS
# ─────────────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sos_sms_notification(self, notification_id: str):
    try:
        notif = SosNotification.objects.select_related(
            'emergency_contact', 'sos_event', 'sos_event__profile'
        ).get(id=notification_id)
    except SosNotification.DoesNotExist:
        logger.warning(f'[SMS] Notificação {notification_id} não encontrada.')
        return

    contact = notif.emergency_contact
    event = notif.sos_event
    profile = event.profile

    if not contact or not contact.phone_number:
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = 'Contato sem telefone.'
        notif.last_attempt_at = timezone.now()
        notif.save(update_fields=['delivery_status', 'error_message', 'last_attempt_at'])
        return

    phone = normalize_phone_br(contact.phone_number)
    if not phone:
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = 'Telefone inválido.'
        notif.last_attempt_at = timezone.now()
        notif.save(update_fields=['delivery_status', 'error_message', 'last_attempt_at'])
        return

    location = ''
    if event.latitude and event.longitude:
        location = f' https://maps.google.com/?q={event.latitude},{event.longitude}'

    body = (
        f'ALERTA SOS: {profile.full_name} acionou emergencia em '
        f'{event.event_datetime.strftime("%d/%m/%Y %H:%M")}.{location} '
        f'Ligue 192 (SAMU) se necessario.'
    )

    ok, error = SmsService.send(phone, body)

    notif.last_attempt_at = timezone.now()
    if ok:
        notif.delivery_status = NotificationDeliveryStatus.ENTREGUE
        notif.error_message = None
    else:
        notif.retry_count = (notif.retry_count or 0) + 1
        notif.delivery_status = NotificationDeliveryStatus.FALHOU
        notif.error_message = (error or 'Erro desconhecido')[:500]

    notif.save(update_fields=[
        'delivery_status', 'last_attempt_at', 'error_message', 'retry_count',
    ])
    if not ok and self.request.retries < self.max_retries:
        raise self.retry(exc=Exception(error or 'Erro SMS'))


# ─────────────────────────────────────────────────────────────
# Push (Expo)
# ─────────────────────────────────────────────────────────────

@shared_task
def send_sos_push_notification(sos_event_id: str):
    """
    Envia push para o usuário que acionou e para os cuidadores ativos.
    Requer que o app Expo tenha registrado os tokens via ExpoPushToken.
    """
    from apps.emergency.models import SosEventsLog, ExpoPushToken

    try:
        event = SosEventsLog.objects.select_related('profile').get(id=sos_event_id)
    except SosEventsLog.DoesNotExist:
        return

    profile = event.profile
    user_ids = {profile.owner_user_id}

    # Inclui cuidadores ativos
    caregiver_ids = profile.caregiver_links.filter(
        status='ATIVO', caregiver_user__isnull=False,
    ).values_list('caregiver_user_id', flat=True)
    user_ids.update(caregiver_ids)

    tokens = list(
        ExpoPushToken.objects
        .filter(user_id__in=user_ids, is_active=True)
        .values_list('token', flat=True)
    )
    if not tokens:
        logger.info('[Push] Nenhum token Expo registrado.')
        return

    sent, _ = PushService.send(
        push_tokens=tokens,
        title=f'🚨 SOS acionado — {profile.full_name}',
        body='Um alerta de emergência foi disparado. Toque para ver detalhes.',
        data={'sos_event_id': str(event.id), 'type': 'SOS_ALERT'},
        priority='high',
    )
    logger.info(f'[Push] {sent} notificações enviadas para SOS {event.id}')


# ─────────────────────────────────────────────────────────────
# Dispatcher principal
# ─────────────────────────────────────────────────────────────

@shared_task
def dispatch_sos_notifications(sos_event_id: str):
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

    for notif in notifications:
        # WhatsApp
        send_sos_whatsapp_notification.delay(str(notif.id))
        # SMS
        send_sos_sms_notification.delay(str(notif.id))
        # Push (1 por evento, não por contato)
    # Push é único para o evento (usuário + cuidadores)
    send_sos_push_notification.delay(str(event.id))

    logger.info(
        f'[Dispatcher] {notifications.count()} notificações agendadas '
        f'(WhatsApp + SMS) + 1 push para SOS {sos_event_id}'
    )
