from django.db.models import QuerySet
from apps.emergency.models import (
    SosEventsLog,
    StatusSosEvents,
)
from apps.records.models import Profile


def get_active_sos_events(profile: Profile) -> QuerySet[SosEventsLog]:
    """Retorna eventos SOS ativos (não resolvidos nem falsos alarmes) do perfil."""
    return SosEventsLog.objects.filter(
        profile=profile,
        status__in=[StatusSosEvents.ALERTA_DISPARADO, StatusSosEvents.SOCORRO_A_CAMINHO]
    ).order_by('-event_datetime')