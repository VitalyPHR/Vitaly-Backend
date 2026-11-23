from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.ai.models import AiAssistantChat
from apps.ai.models.ai_consent import AiConsent
from apps.ai.selectors.ai_assistant_chat_selector import accessible_profile
from apps.ai.serializers.ai_assistant_chat_serializer import ChatInputSerializer, ConsentInputSerializer
from apps.ai.services.ai_assistant_chat_service import send_message, require_consent
from apps.sharing.models import AccessAuditLog, AuditAction
from common.services import log_audit_action
from django.shortcuts import get_object_or_404


class ConsentView(APIView):
    # Herda IsAuthenticated e FingerprintPermission das configurações DRF.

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

    def post(self, request, profile_id):
        profile = accessible_profile(request.user, profile_id)
        serializer = ChatInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(send_message(request.user, profile, serializer.validated_data))


class ChatHistoryView(APIView):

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
