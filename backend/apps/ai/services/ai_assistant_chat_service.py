import uuid
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from redis import Redis
from redis.exceptions import RedisError, LockError
from rest_framework.exceptions import PermissionDenied, ValidationError, APIException
from django.shortcuts import get_object_or_404
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.sharing.models import AccessAuditLog
from .context_builder import build_context
from .internal_client import generate, AiUnavailable


class ChatUnavailable(APIException):
    status_code = 503
    default_detail = 'Serviço de IA temporariamente indisponível.'


def require_consent(user, profile, lock=False):
    consents = AiConsent.objects.select_for_update() if lock else AiConsent.objects
    if not consents.filter(user=user, profile=profile, revoked_at__isnull=True,
                                   terms_version=settings.AI_CONSENT_VERSION).exists():
        raise PermissionDenied('Conceda consentimento específico para IA neste perfil.')


def send_message(user, profile, data):
    require_consent(user, profile)
    redis = Redis.from_url(settings.AI_REDIS_URL, socket_timeout=3, socket_connect_timeout=3)
    lock = redis.lock('ai:profile-lock:' + str(profile.pk), timeout=60, blocking_timeout=0)
    acquired = False
    try:
        acquired = lock.acquire(blocking=False)
        if not acquired:
            raise ValidationError('Já existe uma solicitação em andamento neste perfil.')
        chat = None
        if data.get('chat_id'):
            chat = get_object_or_404(AiAssistantChat, pk=data['chat_id'], profile=profile)
        history = chat.chat_history if chat else []
        if len(history) >= 200:
            raise ValidationError('Inicie uma nova conversa; limite do histórico atingido.')
        request_id = str(uuid.uuid4())
        messages = [{'role': item['role'], 'content': item['content']} for item in history[-20:]]
        messages.append({'role': 'user', 'content': data['message']})
        result = generate({'request_id': request_id, 'scope': str(profile.pk),
                           'messages': messages, 'context': build_context(profile)})
        # Só persistir o par completo; falhas do provider não deixam mensagens órfãs.
        with transaction.atomic():
            require_consent(user, profile, lock=True)
            from apps.ai.selectors.ai_assistant_chat_selector import accessible_profile
            accessible_profile(user, profile.pk)
            if not type(profile).objects.filter(pk=profile.pk).exists():
                raise PermissionDenied('Perfil indisponível.')
            if chat:
                chat = get_object_or_404(AiAssistantChat.objects.select_for_update(), pk=chat.pk, profile=profile)
            else:
                chat = AiAssistantChat(profile=profile, session_title='Conversa Vitaly', chat_history=[])
            stamp = timezone.now().isoformat()
            chat.chat_history = chat.chat_history + [
                {'role': 'user', 'content': data['message'], 'at': stamp, 'request_id': request_id},
                {'role': 'assistant', 'content': result['answer'], 'at': stamp, 'request_id': request_id}]
            chat.save()
            AccessAuditLog.objects.create(acting_user=user, profile=profile, action='CRIACAO',
                                          resource_type='ai_chat_message', resource_id=chat.pk)
        return {'chat_id': str(chat.pk), **result}
    except (AiUnavailable, RedisError):
        raise ChatUnavailable() from None
    finally:
        if acquired:
            try:
                lock.release()
            except (RedisError, LockError):
                pass  # O TTL libera o lock em caso de perda de conexão.
        redis.close()
