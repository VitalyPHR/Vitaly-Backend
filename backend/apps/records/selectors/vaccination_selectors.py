from django.db.models import QuerySet
from apps.records.models import (
    VaccinationRecord,
)
from apps.users.models import Profile


def get_profile_vaccinations(profile: Profile) -> QuerySet[VaccinationRecord]:
    """Retorna a carteira de vacinação do perfil."""
    return VaccinationRecord.objects.filter(profile=profile).order_by('-administered_at')