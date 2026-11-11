from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.models import Profile
from apps.records.permissions import HasProfileAccess

from apps.sharing.models import SharedLink, SharedLinkScope, AuditAction
from common.services import log_audit_action
from apps.sharing.serializers import (
    SharedLinkCreateSerializer,
    SharedLinkSerializer,
)
from apps.sharing.services.sharing_services import (
    create_shared_link,
    revoke_shared_link,
)
from apps.sharing.selectors.sharing_selectors import get_profile_shared_links


class SharedLinkListCreateView(generics.ListCreateAPIView):
    """
    GET  → lista os links de um perfil (`?profile_id=<uuid>`)
    POST → cria um novo link compartilhado

    Permissões:
    - Apenas o dono do perfil ou cuidador ativo pode listar/criar.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SharedLinkSerializer

    # ─── GET ───────────────────────────────────────────
    def get_queryset(self):
        profile_id = self.request.query_params.get('profile_id')
        if not profile_id:
            raise ValidationError(
                {"profile_id": "Este parâmetro é obrigatório para listar links."}
            )

        profile = get_object_or_404(Profile, id=profile_id)
        if not HasProfileAccess().has_object_permission(self.request, self, profile):
            raise PermissionDenied("Você não tem permissão para acessar este perfil.")

        active_only = self.request.query_params.get('active_only', 'true').lower() == 'true'

        log_audit_action(
            acting_user=self.request.user,
            profile=profile,
            action=AuditAction.VISUALIZACAO,
            resource_type='SHARED_LINK_LIST',
            resource_id=None,
            request=self.request
        )
        return get_profile_shared_links(profile, active_only=active_only)

    # ─── POST ──────────────────────────────────────────
    def post(self, request, *args, **kwargs):
        serializer = SharedLinkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        profile = get_object_or_404(Profile, id=data['profile_id'])

        if not HasProfileAccess().has_object_permission(request, self, profile):
            raise PermissionDenied("Você não tem permissão para este perfil.")

        link = create_shared_link(
            profile=profile,
            created_by_user=request.user,
            scope=data['scope'],
            expires_at=data['expires_at'],
            resource_id=data.get('resource_id'),
            max_views=data.get('max_views'),
            ip_address=self._get_client_ip(request),
        )

        log_audit_action(
            acting_user=request.user,
            profile=profile,
            action=AuditAction.CRIACAO,
            resource_type='SHARED_LINK',
            resource_id=link.id,
            request=request
        )

        return Response(
            SharedLinkSerializer(link).data,
            status=status.HTTP_201_CREATED,
        )

    @staticmethod
    def _get_client_ip(request):
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            return xff.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')


class SharedLinkDetailView(generics.RetrieveAPIView):
    """
    GET → detalhe de um link compartilhado.
    """
    serializer_class = SharedLinkSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = SharedLink.objects.all()
    lookup_field = 'id'

    def get_object(self):
        link = super().get_object()
        if not HasProfileAccess().has_object_permission(
            self.request, self, link.profile
        ):
            raise PermissionDenied("Você não tem permissão para acessar este link.")
        return link


class SharedLinkRevokeView(APIView):
    """
    POST → revoga um link ativo.
    Se o link já estava revogado, retorna erro 400.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id, *args, **kwargs):
        link = get_object_or_404(SharedLink, id=id)

        if not HasProfileAccess().has_object_permission(request, self, link.profile):
            raise PermissionDenied("Você não tem permissão para revogar este link.")

        if link.revoked_at is not None:
            return Response(
                {"detail": "Este link já foi revogado anteriormente."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        link = revoke_shared_link(
            shared_link=link,
            revoked_by_user=request.user,
            ip_address=self._get_client_ip(request),
        )

        log_audit_action(
            acting_user=request.user,
            profile=link.profile,
            action=AuditAction.REMOCAO,
            resource_type='SHARED_LINK',
            resource_id=link.id,
            request=request
        )

        return Response(SharedLinkSerializer(link).data, status=status.HTTP_200_OK)

    @staticmethod
    def _get_client_ip(request):
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            return xff.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')