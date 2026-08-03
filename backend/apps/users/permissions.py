from rest_framework import permissions
from apps.users.models import UserRoles, ConsentType, ConsentRecord

class IsSelfOrAdmin(permissions.BasePermission):
    """
    Permite acesso apenas se o usuário logado for o próprio dono da conta ou um Admin.
    """
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
            
        return obj == request.user or request.user.role == UserRoles.ADMIN or request.user.is_staff


class IsAdminUserRole(permissions.BasePermission):
    """
    Permite acesso apenas a usuários com o papel ADMIN no modelo.
    """
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            (request.user.role == UserRoles.ADMIN or request.user.is_staff)
        )


class HasHealthDataConsent(permissions.BasePermission):
    """
    Garante que o usuário possui um consentimento ativo (não revogado) 
    para processamento de DADOS SENSÍVEIS DE SAÚDE.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
            
        return ConsentRecord.objects.filter(
            user=request.user,
            consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
            revoked_at__isnull=True
        ).exists()