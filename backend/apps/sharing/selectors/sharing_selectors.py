from typing import Optional
from django.db.models import QuerySet, Q, F
from django.utils import timezone
from apps.sharing.models import SharedLink, AccessAuditLog
from apps.records.models import Profile


def get_valid_shared_link_by_token(access_token: str) -> Optional[SharedLink]:
    """
    Recupera um SharedLink pelo token APENAS se ele for válido no momento atual
    (não expirado, não revogado e abaixo do limite max_views).
    """
    now = timezone.now()
    link = SharedLink.objects.filter(
        access_token=access_token,
        expires_at__gt=now,
        revoked_at__isnull=True
    ).select_related('profile').first()

    if link and link.max_views is not None and link.view_count >= link.max_views:
        return None

    return link


def get_profile_shared_links(profile: Profile, active_only: bool = True) -> QuerySet[SharedLink]:
    """Retorna os links de compartilhamento gerados para um determinado perfil."""
    queryset = SharedLink.objects.filter(profile=profile)
    if active_only:
        now = timezone.now()
        queryset = queryset.filter(
            expires_at__gt=now,
            revoked_at__isnull=True
        ).filter(
            Q(max_views__isnull=True) | Q(view_count__lt=F('max_views'))
        )
    return queryset.order_by('-created_at')


def get_profile_audit_logs(profile: Profile) -> QuerySet[AccessAuditLog]:
    """Retorna o histórico imutável de auditoria de acessos de um perfil."""
    return AccessAuditLog.objects.filter(profile=profile).select_related('acting_user').order_by('-created_at')