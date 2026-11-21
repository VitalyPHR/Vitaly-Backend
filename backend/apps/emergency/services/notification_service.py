import logging
from typing import Optional, Tuple

from django.conf import settings
from expo_server_sdk import (
    ExpoPushMessage,
    ExpoPushTicket,
    ExpoPushClient,
)
from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client as TwilioClient

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# WhatsApp (Twilio)
# ─────────────────────────────────────────────────────────────

class WhatsAppService:
    """Envia mensagens de texto via WhatsApp usando Twilio."""

    @staticmethod
    def _get_client() -> Optional[TwilioClient]:
        sid = getattr(settings, 'TWILIO_ACCOUNT_SID', None)
        token = getattr(settings, 'TWILIO_AUTH_TOKEN', None)
        if not sid or not token:
            logger.warning('[WhatsApp] Twilio não configurado.')
            return None
        return TwilioClient(sid, token)

    @classmethod
    def send(cls, to_phone: str, body: str) -> Tuple[bool, Optional[str]]:
        """
        Envia mensagem via WhatsApp.
        `to_phone` deve estar em formato E.164 (ex: +5511999999999).
        Retorna (sucesso, mensagem_de_erro).
        """
        client = cls._get_client()
        if client is None:
            return False, 'Twilio não configurado.'

        from_whatsapp = getattr(settings, 'TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')
        to_whatsapp = f'whatsapp:{to_phone}' if not to_phone.startswith('whatsapp:') else to_phone

        try:
            msg = client.messages.create(
                from_=from_whatsapp,
                to=to_whatsapp,
                body=body,
            )
            logger.info(f'[WhatsApp] Enviado para {to_phone} (sid={msg.sid})')
            return True, None
        except TwilioRestException as exc:
            logger.error(f'[WhatsApp] Falha para {to_phone}: {exc.msg}')
            return False, exc.msg
        except Exception as exc:
            logger.exception(f'[WhatsApp] Erro inesperado para {to_phone}')
            return False, str(exc)


# ─────────────────────────────────────────────────────────────
# SMS (Twilio)
# ─────────────────────────────────────────────────────────────

class SmsService:
    """Envia SMS usando Twilio."""

    @staticmethod
    def _get_client() -> Optional[TwilioClient]:
        sid = getattr(settings, 'TWILIO_ACCOUNT_SID', None)
        token = getattr(settings, 'TWILIO_AUTH_TOKEN', None)
        if not sid or not token:
            logger.warning('[SMS] Twilio não configurado.')
            return None
        return TwilioClient(sid, token)

    @classmethod
    def send(cls, to_phone: str, body: str) -> Tuple[bool, Optional[str]]:
        client = cls._get_client()
        if client is None:
            return False, 'Twilio não configurado.'

        from_sms = getattr(settings, 'TWILIO_SMS_FROM', None)
        if not from_sms:
            return False, 'Número SMS não configurado (TWILIO_SMS_FROM).'

        try:
            msg = client.messages.create(
                from_=from_sms,
                to=to_phone,
                body=body[:1600],  # limite técnico do SMS
            )
            logger.info(f'[SMS] Enviado para {to_phone} (sid={msg.sid})')
            return True, None
        except TwilioRestException as exc:
            logger.error(f'[SMS] Falha para {to_phone}: {exc.msg}')
            return False, exc.msg
        except Exception as exc:
            logger.exception(f'[SMS] Erro inesperado para {to_phone}')
            return False, str(exc)


# ─────────────────────────────────────────────────────────────
# Push (Expo)
# ─────────────────────────────────────────────────────────────

class PushService:
    """Envia push notifications via Expo Server SDK."""

    _client = None

    @classmethod
    def _get_client(cls) -> Optional[ExpoPushClient]:
        if not getattr(settings, 'EXPO_PUSH_ENABLED', False):
            logger.debug('[Push] Expo Push desabilitado.')
            return None
        if cls._client is None:
            cls._client = ExpoPushClient()
        return cls._client

    @classmethod
    def send(
        cls,
        push_tokens: list[str],
        title: str,
        body: str,
        data: Optional[dict] = None,
        sound: str = 'default',
        priority: str = 'high',
    ) -> Tuple[int, list[ExpoPushTicket]]:
        """
        Envia push para uma lista de tokens.
        Retorna (quantidade_enviada, tickets).
        """
        client = cls._get_client()
        if client is None or not push_tokens:
            return 0, []

        messages = [
            ExpoPushMessage(
                to=token,
                title=title,
                body=body,
                data=data or {},
                sound=sound,
                priority=priority,
            )
            for token in push_tokens
        ]

        try:
            tickets = client.send_push_messages(messages)
            ok = sum(1 for t in tickets if t.status == 'ok')
            for t in tickets:
                if t.status != 'ok':
                    logger.warning(f'[Push] Falha no ticket: {t.message}')
            logger.info(f'[Push] Enviados {ok}/{len(messages)}')
            return ok, tickets
        except Exception as exc:
            logger.exception('[Push] Erro ao enviar via Expo')
            return 0, []


# ─────────────────────────────────────────────────────────────
# Helper para formatar telefone
# ─────────────────────────────────────────────────────────────

def normalize_phone_br(raw: str) -> Optional[str]:
    """
    Normaliza telefone brasileiro para E.164.
    Ex: '11982070861' → '+5511982070861'
    """
    if not raw:
        return None
    digits = ''.join(c for c in raw if c.isdigit())
    if not digits:
        return None
    if digits.startswith('55') and len(digits) >= 12:
        return f'+{digits}'
    if len(digits) in (10, 11):
        return f'+55{digits}'
    return None