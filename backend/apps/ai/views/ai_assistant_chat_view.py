from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.ai.selectors.ai_assistant_chat_selector import accessible_profile
from apps.ai.serializers.ai_assistant_chat_serializer import (
    ChatInputSerializer, ConsentInputSerializer,
    ChatResponseSerializer, ChatHistoryResponseSerializer,
)
from apps.ai.services.ai_assistant_chat_service import send_message, require_consent
from apps.sharing.models import AccessAuditLog, AuditAction
from common.services import log_audit_action
from django.shortcuts import get_object_or_404


AI_AUTH_DESCRIPTION = (
    'Faça login em /api/auth/login/ no mesmo navegador e endereço do Swagger. '
    'O navegador envia os cookies vitaly_access e vitaly_fingerprint. '
    'Login no Admin não substitui o login da API. Use somente dados fictícios. '
    'Chaves de provedores e token interno ficam no .env; não os envie nesta API.'
)
AI_ACCESS_ERRORS = {
    401: OpenApiResponse(description='JWT ausente, inválido ou expirado.'),
    403: OpenApiResponse(description='Fingerprint inválido ou consentimento de IA ausente/revogado.'),
    404: OpenApiResponse(description='Perfil ou conversa inexistente/inacessível.'),
}


class ConsentView(APIView):
    # Herda IsAuthenticated e FingerprintPermission das configurações DRF.

    @extend_schema(
        tags=['IA'], summary='Conceder ou revogar consentimento de IA',
        description=AI_AUTH_DESCRIPTION + ' terms_version deve corresponder a AI_CONSENT_VERSION.',
        request=ConsentInputSerializer,
        responses={200: ConsentInputSerializer, **AI_ACCESS_ERRORS,
                   400: OpenApiResponse(description='Campos ou versão do consentimento inválidos.')},
        examples=[
            OpenApiExample('Conceder', value={'granted': True, 'terms_version': 'ai-dev-v1'}, request_only=True),
            OpenApiExample('Revogar', value={'granted': False, 'terms_version': 'ai-dev-v1'}, request_only=True),
        ],
    )
    def post(self, request, profile_id):
        profile = accessible_profile(request.user, profile_id)
        serializer = ConsentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data['terms_version'] != settings.AI_CONSENT_VERSION:
            raise ValidationError('Versão do consentimento inválida.')
        with transaction.atomic():
            if data['granted']:
                AiConsent.objects.update_or_create(user=request.user, profile=profile, defaults={
                    'terms_version': data['terms_version'], 'granted_at': timezone.now(), 'revoked_at': None})
            else:
                AiConsent.objects.filter(user=request.user, profile=profile).update(revoked_at=timezone.now())
            
            log_audit_action(
                acting_user=request.user,
                profile=profile,
                action=AuditAction.EDICAO,
                resource_type='ai_consent_granted' if data['granted'] else 'ai_consent_revoked',
                resource_id=profile.pk,
            )
        return Response({'granted': data['granted'], 'terms_version': settings.AI_CONSENT_VERSION})


class ChatView(APIView):

    @extend_schema(
        tags=['IA'], summary='Enviar mensagem à IA',
        description=AI_AUTH_DESCRIPTION + ' Exige consentimento ativo. '
        'Omita chat_id para iniciar; envie o UUID retornado para continuar. '
        'AI_MODE=mock retorna simulated=true; live chama o provedor configurado.',
        request=ChatInputSerializer,
        responses={200: ChatResponseSerializer, **AI_ACCESS_ERRORS,
                   400: OpenApiResponse(description='Entrada inválida, solicitação em andamento ou limite do histórico.'),
                   429: OpenApiResponse(description='Limite de requisições atingido; Retry-After: 60.'),
                   503: OpenApiResponse(description='Serviço de IA indisponível; nenhuma mensagem parcial persistida.')},
        examples=[
            OpenApiExample('Nova conversa', value={'message': 'Explique os dados fictícios do meu perfil.'}, request_only=True),
            OpenApiExample('Continuar conversa', value={
                'chat_id': '11111111-1111-4111-8111-111111111111',
                'message': 'Resuma sua resposta anterior.',
            }, request_only=True),
        ],
    )
    def post(self, request, profile_id):
        profile = accessible_profile(request.user, profile_id)
        serializer = ChatInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(send_message(request.user, profile, serializer.validated_data))


class ChatHistoryView(APIView):

    @extend_schema(
        tags=['IA'], summary='Consultar histórico da conversa de IA',
        description=AI_AUTH_DESCRIPTION + ' Exige acesso ao perfil e consentimento próprio ativo.',
        responses={200: ChatHistoryResponseSerializer, **AI_ACCESS_ERRORS},
    )
    def get(self, request, profile_id, chat_id):
        profile = accessible_profile(request.user, profile_id)
        require_consent(request.user, profile)
        chat = get_object_or_404(AiAssistantChat, pk=chat_id, profile=profile)
        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='ai_chat',
            resource_id=chat.pk,
            request=request
        )
        return Response({'chat_id': str(chat.pk), 'messages': chat.chat_history})
