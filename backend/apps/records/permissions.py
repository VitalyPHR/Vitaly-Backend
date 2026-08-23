from rest_framework import permissions
from apps.records.models import (
    CaregiverLink,
    StatusCaregiver,
    CaregiverPermissionLevel,
)
from apps.users.models import Profile


def _extract_profile(obj) -> Profile:
    """Função auxiliar para obter o Profile a partir de qualquer model do records."""
    if isinstance(obj, Profile):
        return obj
    if hasattr(obj, "profile"):
        return obj.profile
    if hasattr(obj, "dependent_profile"):
        return obj.dependent_profile
    return None


class IsProfileOwner(permissions.BasePermission):
    """Garante que apenas o dono/criador do perfil possa realizar a ação."""

    def has_object_permission(self, request, view, obj):
        profile = _extract_profile(obj)
        if not profile or not request.user or not request.user.is_authenticated:
            return False

        return profile.owner_user == request.user


class HasProfileAccess(permissions.BasePermission):
    """
    Permissão granular para Perfis e Prontuários Médicos:
    - Dono: Acesso total (CRUD).
    - Cuidador ATIVO + GESTAO_COMPLETA: Acesso total (CRUD).
    - Cuidador ATIVO + VISUALIZACAO: Apenas métodos de Leitura (GET, HEAD, OPTIONS).
    - Cuidador ATIVO + APENAS_EMERGENCIA: Bloqueado para prontuários gerais.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        profile = _extract_profile(obj)
        if not profile:
            return False

        # 1. Se for o Dono do perfil, libera acesso irrestrito
        if profile.owner_user == request.user or profile.linked_user == request.user:
            return True

        # 2. Se for Cuidador, verifica o vínculo no banco
        caregiver_link = CaregiverLink.objects.filter(
            dependent_profile=profile,
            caregiver_user=request.user,
            status=StatusCaregiver.ATIVO,
        ).first()

        if not caregiver_link:
            return False

        # 3. Validações por Nível de Permissão do Cuidador
        if caregiver_link.permission_level == CaregiverPermissionLevel.GESTAO_COMPLETA:
            return True

        if caregiver_link.permission_level == CaregiverPermissionLevel.VISUALIZACAO:
            return request.method in permissions.SAFE_METHODS

        return False