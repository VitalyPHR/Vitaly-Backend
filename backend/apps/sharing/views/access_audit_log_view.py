from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied

from apps.users.models import Profile
from apps.sharing.models import AccessAuditLog
from apps.sharing.serializers import AccessAuditLogSerializer


class AccessAuditLogListView(generics.ListAPIView):
    """
    Lista o histórico de acessos (LGPD) aos dados do titular.

    Filtros (todos opcionais):
    - `?profile_id=<uuid>`   → filtra por um perfil específico
    - `?action=VISUALIZACAO` → filtra por tipo de ação
    - `?resource_type=MedicalDocument` → filtra por tipo de recurso
    - `?from_date=2026-01-01` → logs a partir desta data
    - `?to_date=2026-12-31`   → logs até esta data

    Se `profile_id` não for informado, retorna os logs de **todos os
    perfis** do usuário (incluindo os que ele é `linked_user`).
    """
    serializer_class = AccessAuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        profile_id = self.request.query_params.get('profile_id')

        # ── Escopo ────────────────────────────────────────
        if profile_id:
            profile = get_object_or_404(Profile, id=profile_id)
            if profile.owner_user != user and profile.linked_user != user:
                raise PermissionDenied(
                    "Você não tem permissão para ver os logs deste perfil."
                )
            queryset = AccessAuditLog.objects.filter(profile=profile)
        else:
            owned_profile_ids = (
                Profile.objects
                .filter(Q(owner_user=user) | Q(linked_user=user))
                .values_list('id', flat=True)
            )
            # Inclui:
            #   1. Logs vinculados a perfis do user
            #   2. Logs sem perfil (LOGIN, LOGOUT, senha, etc.) do próprio user
            queryset = AccessAuditLog.objects.filter(
                Q(profile_id__in=list(owned_profile_ids))
                | Q(profile__isnull=True, acting_user=user)
            )

        # ── Filtros opcionais ─────────────────────────────
        action = self.request.query_params.get('action')
        if action:
            queryset = queryset.filter(action=action.upper())

        resource_type = self.request.query_params.get('resource_type')
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)

        from_date = self.request.query_params.get('from_date')
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)

        to_date = self.request.query_params.get('to_date')
        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)

        return (
            queryset
            .select_related('acting_user', 'profile')
            .order_by('-created_at')
        )


class AccessAuditLogDetailView(generics.RetrieveAPIView):
    """
    Detalhe de um log de auditoria.

    Regras:
    - Se o log tem `profile`, só o owner/linked do perfil pode ver.
    - Se o log **não** tem `profile` (ex: LOGIN/LOGOUT), só o `acting_user`
      ou admins podem ver.
    """
    serializer_class = AccessAuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = AccessAuditLog.objects.all()
    lookup_field = 'id'

    def get_object(self):
        log = super().get_object()
        user = self.request.user

        if log.profile_id is not None:
            profile = log.profile
            if profile.owner_user != user and profile.linked_user != user:
                raise PermissionDenied("Você não tem permissão para acessar este log.")
        else:
            # Logs sem profile (ex: AUTH) só pelo próprio autor ou admin
            if log.acting_user != user and not user.is_staff:
                raise PermissionDenied("Você não tem permissão para acessar este log.")

        return log