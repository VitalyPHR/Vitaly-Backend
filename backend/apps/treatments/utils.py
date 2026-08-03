from apps.treatments.models import Treatment, TreatmentSchedule


def _extract_profile_from_object(obj):
    """Auxiliar para extrair o perfil a partir de Treatment ou TreatmentSchedule."""
    if isinstance(obj, Treatment):
        return obj.profile
    if isinstance(obj, TreatmentSchedule):
        return obj.treatment.profile
    if hasattr(obj, "profile"):
        return obj.profile
    return None
