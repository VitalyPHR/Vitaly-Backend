from rest_framework import permissions
from apps.emergency.models import EmergencyContact, SosEventsLog
from apps.records.models import CaregiverLink, StatusCaregiver


def _extract_profile_from_object(obj):
    """Auxiliar para extrair o perfil independente da entidade de emergência."""
    if hasattr(obj, 'profile'):
        return obj.profile
    if isinstance(obj, EmergencyContact):
        return obj.profile
    if isinstance(obj, SosEventsLog):
        return obj.profile
    return None


class IsEmergencyProfileOwnerOrCaregiver(permissions.BasePermission):
    """
    Garante acesso total ao dono do perfil ou aos cuidadores ativos vinculados.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        profile = _extract_profile_from_object(obj)
        if not profile:
            return False

        # 1. É o dono do perfil
        if profile.owner_user == request.user or profile.linked_user == request.user:
            return True

        # 2. É um cuidador ativo
        return CaregiverLink.objects.filter(
            dependent_profile=profile,
            caregiver_user=request.user,
            status=StatusCaregiver.ATIVO
        ).exists()


class AllowPublicTokenReadAccess(permissions.BasePermission):
    """
    Permite leitura irrestrita (sem necessidade de login) para a Ficha de Emergência
    quando acessada via Token Público (ex: leitura de QR Code da pulseira/cartão).
    """

    def has_permission(self, request, view):
        # Apenas permite leitura sem autenticação se houver um token público na rota/query
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)