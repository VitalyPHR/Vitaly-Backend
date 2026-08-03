from rest_framework import permissions
from django.utils import timezone
from apps.sharing.models import SharedLink
from apps.records.models import CaregiverLink, StatusCaregiver


class IsSharedLinkOwnerOrCaregiver(permissions.BasePermission):
    """
    Garante que apenas o dono do perfil ou cuidadores ativos possam criar,
    visualizar a lista ou revogar links de compartilhamento.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        profile = getattr(obj, 'profile', None)
        if not profile:
            return False

        # 1. Dono do Perfil ou Usuário Vinculado
        if profile.owner_user == request.user or profile.linked_user == request.user:
            return True

        # 2. Cuidador com status ATIVO
        return CaregiverLink.objects.filter(
            dependent_profile=profile,
            caregiver_user=request.user,
            status=StatusCaregiver.ATIVO
        ).exists()


class AllowSharedLinkAccess(permissions.BasePermission):
    """
    Valida se um SharedLink acessado publicamente via token de acesso
    continua válido (não expirou, não foi revogado e não atingiu o limite de acessos).
    """

    def has_object_permission(self, request, view, obj):
        if not isinstance(obj, SharedLink):
            return True

        now = timezone.now()

        # 1. Valida Expiração de Horário
        if obj.expires_at and obj.expires_at <= now:
            return False

        # 2. Valida Revogação Manual
        if obj.revoked_at is not None:
            return False

        # 3. Valida Limite Máximo de Visualizações
        if obj.max_views is not None and obj.view_count >= obj.max_views:
            return False

        return True