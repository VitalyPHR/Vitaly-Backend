from rest_framework import permissions
from apps.records.models import CaregiverLink, StatusCaregiver
from apps.ai.models import AiAssistantChat, AiOcrResult
from .utils import _extract_profile_from_object


class IsAiAssistantOwnerOrCaregiver(permissions.BasePermission):
    """
    Garante acesso aos Chats do Assistente de IA e aos Resultados de OCR apenas para:
    1. O titular/dono do perfil (owner_user) ou usuário vinculado (linked_user).
    2. Cuidadores com vínculo ATIVO associados ao perfil dependente.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        profile = _extract_profile_from_object(obj)
        if not profile:
            return False

        # 1. É o titular/dono do perfil ou usuário vinculado
        if profile.owner_user == request.user or profile.linked_user == request.user:
            return True

        # 2. É um cuidador ativo
        return CaregiverLink.objects.filter(
            dependent_profile=profile,
            caregiver_user=request.user,
            status=StatusCaregiver.ATIVO
        ).exists()