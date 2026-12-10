import uuid
import re
import unicodedata
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from redis import Redis
from redis.exceptions import RedisError, LockError
from rest_framework.exceptions import PermissionDenied, ValidationError, APIException, Throttled
from django.shortcuts import get_object_or_404
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.sharing.models import AccessAuditLog
from apps.users.models import Profile, ProfileTypes
from apps.ai.selectors.ai_assistant_chat_selector import accessible_profile
from .context_builder import build_context
from .internal_client import generate, AiUnavailable, AiRateLimited


class ChatUnavailable(APIException):
    status_code = 503
    default_detail = 'Serviço de IA temporariamente indisponível.'


def _normalize(message):
    return ''.join(char for char in unicodedata.normalize('NFKD', message.casefold())
                   if not unicodedata.combining(char))


def _asks_for_profile_diagnoses(text):
    return (bool(re.search(r'\b(diagnostico|diagnosticos|doenca|doencas|condicoes cronicas)\b', text))
            and bool(re.search(r'\b(meu|minha|meus|minhas|perfil|prontuario|historico|consta|constam|registrado|registrados)\b', text)))


def _record_answer(user, profile, text):
    if re.search(r'\b(como|posso|devo|deveria|recomenda|recomendadas?|atrasadas?|faltam?)\b', text):
        return None
    if re.search(r'\bdependentes?\b', text) and re.search(
        r'\b(meus?|minhas?|quem|quais|liste|cadastrad[oa]s?|registrad[oa]s?)\b', text
    ):
        names = Profile.objects.filter(
            owner_user=user,
            profile_type__in=[ProfileTypes.DEPENDENTE_CRIANCA, ProfileTypes.DEPENDENTE_IDOSO],
        ).order_by('full_name', 'pk').values_list('full_name', flat=True)[:21]
        heading, empty = 'Dependentes cadastrados na sua conta:', 'Sua conta não tem dependentes cadastrados.'
    elif re.search(r'\b(vacinas?|vacinacao|imunizacoes?)\b', text) and re.search(
        r'\b(perfil|prontuario|carteira|minhas?|tomei|constam?|cadastrad[oa]s?|registrad[oa]s?)\b', text
    ):
        vaccines = profile.vaccination_records.order_by('-administered_at', 'pk').values_list(
            'vaccine_name', 'dose_label', 'administered_at',
        )[:21]
        names = [f'{name} ({dose}, {date:%d/%m/%Y})' if dose else f'{name} ({date:%d/%m/%Y})'
                 for name, dose, date in vaccines]
        heading, empty = 'Vacinas registradas neste perfil:', 'Não há vacinas registradas neste perfil.'
    else:
        return None

    names = list(names)
    if not names:
        return empty
    # Escape Markdown supplied by users before rendering the local response.
    items = ['- ' + re.sub(r'([\\`*_{}\[\]<>()#!|~])', r'\\\1', ' '.join(name.split()))
             for name in names[:20]]
    if len(names) > 20:
        items.append('Consulte o prontuário para ver os demais registros.')
    return '\n'.join([heading, '', *items])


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
        text = _normalize(data['message'])
        answer = _record_answer(user, profile, text)
        if answer is not None:
            # This history is shared by profile. Keep account-scoped results in the requesting session.
            return {'chat_id': str(chat.pk) if chat else None, 'request_id': request_id,
                    'answer': answer, 'provider': 'vitaly', 'model': 'profile-records',
                    'simulated': False, 'cached': False}
        # Mensagens de pesquisas antigas não entram no contexto do chat de perfil.
        relevant_history = [item for item in history if item.get('mode') != 'web']
        messages = [{'role': item['role'], 'content': item['content']} for item in relevant_history[-20:]]
        messages.append({'role': 'user', 'content': data['message']})
        if _asks_for_profile_diagnoses(text):
            result = {'request_id': request_id,
                      'answer': ('Não tenho acesso a diagnósticos clínicos do seu perfil neste chat. '
                                 'Recebo apenas alergias e tratamentos ativos cadastrados no Vitaly. '
                                 'Não posso inferir diagnósticos a partir deles.'),
                      'provider': 'vitaly', 'model': 'profile-scope',
                      'simulated': False, 'cached': False}
        else:
            result = generate({'request_id': request_id, 'scope': str(profile.pk),
                               'messages': messages, 'context': build_context(profile)})
        # Só persistir o par completo; falhas do provider não deixam mensagens órfãs.
        with transaction.atomic():
            require_consent(user, profile, lock=True)
            accessible_profile(user, profile.pk)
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
    except AiRateLimited:
        raise Throttled(wait=60, detail='Limite de solicitações de IA atingido.') from None
    except (AiUnavailable, RedisError):
        raise ChatUnavailable() from None
    finally:
        if acquired:
            try:
                lock.release()
            except (RedisError, LockError):
                pass  # O TTL libera o lock em caso de perda de conexão.
        redis.close()
