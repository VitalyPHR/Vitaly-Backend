from typing import Optional
from django.db.models import QuerySet
from apps.emergency.models import (
    EmergencyProfile,
    EmergencyContact,
    SosEventsLog,
    StatusSosEvents,
)
from apps.records.models import Profile


def get_emergency_profile_by_token(public_token: str) -> Optional[EmergencyProfile]:
    """Recupera a Ficha de Emergência a partir do token público do QR Code."""
    return EmergencyProfile.objects.filter(public_token=public_token).select_related("profile").first()


def get_emergency_profile_by_profile(profile: Profile) -> Optional[EmergencyProfile]:
    """Busca a ficha de emergência associada a um perfil."""
    return EmergencyProfile.objects.filter(profile=profile).first()
