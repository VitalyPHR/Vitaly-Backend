import secrets
from datetime import datetime
from typing import Optional
from django.db import transaction, models
from django.utils import timezone
from apps.sharing.models import SharedLink, AccessAuditLog, AuditAction
from apps.records.models import Profile


def generate_unique_access_token() -> str:
    """Gera um token seguro e único para URLs de compartilhamento."""
    while True:
        token = secrets.token_urlsafe(24)
        if not SharedLink.objects.filter(access_token=token).exists():
            return token


def log_access_audit(
    acting_user,
    profile: Optional[Profile],
    action: str,
    resource_type: str,
    resource_id=None,
    ip_address: Optional[str] = None
) -> AccessAuditLog:
    """
    Cria uma entrada imutável no log de auditoria.
    Esta função garante o rastreio de ações em conformidade com regulações de privacidade.
    """
    return AccessAuditLog.objects.create(
        acting_user=acting_user,
        profile=profile,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address
    )


@transaction.atomic
def create_shared_link(
    profile: Profile,
    created_by_user,
    scope: str,
    expires_at: datetime,
    resource_id=None,
    max_views: Optional[int] = None,
    ip_address: Optional[str] = None
) -> SharedLink:
    """Cria um link de compartilhamento temporário e registra a ação no log de auditoria."""
    access_token = generate_unique_access_token()

    shared_link = SharedLink.objects.create(
        profile=profile,
        created_by_user=created_by_user,
        scope=scope,
        resource_id=resource_id,
        access_token=access_token,
        expires_at=expires_at,
        max_views=max_views
    )

    # Registro automático de auditoria para o evento de compartilhamento
    log_access_audit(
        acting_user=created_by_user,
        profile=profile,
        action=AuditAction.COMPARTILHAMENTO,
        resource_type='SharedLink',
        resource_id=shared_link.id,
        ip_address=ip_address
    )

    return shared_link


@transaction.atomic
def consume_shared_link(
    shared_link: SharedLink,
    acting_user=None,
    ip_address: Optional[str] = None
) -> bool:
    """
    Consome uma visualização do link (incrementando o contador atomicamente)
    e grava o evento de leitura no log de auditoria.
    Retorna True se o consumo foi realizado com sucesso.
    """
    now = timezone.now()

    # Checagens preventivas
    if shared_link.expires_at <= now or shared_link.revoked_at is not None:
        return False

    if shared_link.max_views is not None and shared_link.view_count >= shared_link.max_views:
        return False

    # Incremento atômico para evitar Race Condition
    SharedLink.objects.filter(id=shared_link.id).update(view_count=models.F('view_count') + 1)
    shared_link.refresh_from_db()

    # Gravação do Log de Leitura
    log_access_audit(
        acting_user=acting_user,
        profile=shared_link.profile,
        action=AuditAction.VISUALIZACAO,
        resource_type=shared_link.scope,
        resource_id=shared_link.resource_id or shared_link.id,
        ip_address=ip_address
    )

    return True


def revoke_shared_link(shared_link: SharedLink, revoked_by_user, ip_address: Optional[str] = None) -> SharedLink:
    """Revoga um link de compartilhamento ativo imediatamente."""
    shared_link.revoked_at = timezone.now()
    shared_link.save()

    log_access_audit(
        acting_user=revoked_by_user,
        profile=shared_link.profile,
        action=AuditAction.EDICAO,
        resource_type='SharedLink',
        resource_id=shared_link.id,
        ip_address=ip_address
    )

    return shared_link