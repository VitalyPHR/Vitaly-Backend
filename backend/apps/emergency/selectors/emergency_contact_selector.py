from django.db.models import QuerySet
from apps.emergency.models import (
    EmergencyContact,
)
from apps.records.models import Profile


def get_profile_emergency_contacts(profile: Profile) -> QuerySet[EmergencyContact]:
    """Retorna os contatos de emergência do perfil ordenados pela prioridade."""
    return EmergencyContact.objects.filter(profile=profile).order_by("priority_order", "created_at")
