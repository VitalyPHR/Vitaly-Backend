from apps.ai.models import AiAssistantChat, AiOcrResult


def _extract_profile_from_object(obj):
    """
    Auxiliar para extrair o perfil a partir de AiAssistantChat ou AiOcrResult.
    """
    if isinstance(obj, AiAssistantChat):
        return obj.profile
    if isinstance(obj, AiOcrResult):
        return obj.document.profile if obj.document else None
    if hasattr(obj, 'profile'):
        return obj.profile
    if hasattr(obj, 'document') and hasattr(obj.document, 'profile'):
        return obj.document.profile
    return None
