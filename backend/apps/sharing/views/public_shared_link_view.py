from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from common.services import log_audit_action

from apps.sharing.models import SharedLink, SharedLinkScope, AuditAction
from apps.sharing.serializers import PublicSharedLinkEnvelopeSerializer
from apps.sharing.services.sharing_services import consume_shared_link
from apps.sharing.services.public_response_service import (
    build_emergency_response,
    build_document_response,
    build_full_record_response,
)


SCOPE_BUILDERS = {
    SharedLinkScope.PERFIL_EMERGENCIA: build_emergency_response,
    SharedLinkScope.DOCUMENTO_UNICO: build_document_response,
    SharedLinkScope.PRONTUARIO_COMPLETO: build_full_record_response,
}


class PublicSharedLinkView(APIView):
    """
    Acesso público a um recurso compartilhado, via token.

    Sem autenticação. Valida:
    - Expiração (`expires_at`)
    - Revogação (`revoked_at`)
    - Limite de visualizações (`max_views`)

    Em caso de sucesso:
    - Incrementa `view_count` atomicamente
    - Registra em `AccessAuditLog` (LGPD)
    - Retorna `{ link: {...}, data: {...} }` de acordo com o scope
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token, *args, **kwargs):
        link = get_object_or_404(SharedLink, access_token=token)

        # ── Validações de estado ────────────────────────────
        if link.revoked_at is not None:
            return Response(
                {"detail": "Este link foi revogado."},
                status=status.HTTP_410_GONE,
            )
        if link.expires_at <= timezone.now():
            return Response(
                {"detail": "Este link expirou."},
                status=status.HTTP_410_GONE,
            )
        if link.max_views is not None and link.view_count >= link.max_views:
            return Response(
                {"detail": "Este link atingiu o limite de visualizações."},
                status=status.HTTP_410_GONE,
            )

        # ── Consumo atômico (incrementa view_count + loga auditoria) ──
        ip = self._get_client_ip(request)
        consumed = consume_shared_link(shared_link=link, ip_address=ip)
        if not consumed:
            return Response(
                {"detail": "Não foi possível consumir este link."},
                status=status.HTTP_410_GONE,
            )

        # ── Monta a resposta por scope ───────────────────────
        builder = SCOPE_BUILDERS.get(link.scope)
        if not builder:
            return Response(
                {"detail": "Escopo desconhecido."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        data = builder(link)

        # Para DOCUMENTO_UNICO, se o documento não existir mais,
        # devolvemos 410 (o recurso referenciado sumiu).
        if link.scope == SharedLinkScope.DOCUMENTO_UNICO and not data:
            return Response(
                {"detail": "O documento compartilhado não está mais disponível."},
                status=status.HTTP_410_GONE,
            )
        
        log_audit_action(
            acting_user=None,
            profile=link.profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='SHARED_LINK',
            resource_id=link.id,
            request=request
        )

        return Response({
            "link": PublicSharedLinkEnvelopeSerializer(link).data,
            "data": data,
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _get_client_ip(request):
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            return xff.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')