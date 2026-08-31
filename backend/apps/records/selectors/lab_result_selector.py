from django.db.models import QuerySet
from apps.records.models import (
    LabResult,
)
from apps.users.models import Profile

def get_profile_lab_results(profile: Profile) -> QuerySet[LabResult]:
    """Retorna o histórico de exames laboratoriais ordenados por data de coleta."""
    return LabResult.objects.filter(profile=profile).order_by('-collected_at')