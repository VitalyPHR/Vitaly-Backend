from rest_framework import permissions
from apps.records.models import CaregiverLink, StatusCaregiver
from apps.treatments.models import Treatment, TreatmentSchedule
from .utils import _extract_profile_from_object

class IsTreatmentOwnerOrCaregiver(permissions.BasePermission):
    """
    Garante acesso aos Tratamentos e Agendamentos apenas para:
    1. O dono do perfil (owner_user) ou usuário vinculado (linked_user).
    2. Cuidadores ativos associados ao perfil dependente.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        profile = _extract_profile_from_object(obj)
        if not profile:
            return False

        # 1. É o titular/dono do perfil
        if profile.owner_user == request.user or profile.linked_user == request.user:
            return True

        # 2. É um cuidador ativo
        return CaregiverLink.objects.filter(
            dependent_profile=profile,
            caregiver_user=request.user,
            status=StatusCaregiver.ATIVO
        ).exists()


class IsReadOnlyOrAdminForCatalog(permissions.BasePermission):
    """
    Permite leitura do Catálogo de Medicamentos e Interações para qualquer usuário
    autenticado, mas restringe escrita/edição para administradores.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff or request.user.is_superuser