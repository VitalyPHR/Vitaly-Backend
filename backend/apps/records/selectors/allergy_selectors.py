from django.db.models import QuerySet, Q
from apps.records.models import (
    Profile,
    Allergy,
)


def get_profile_allergies(profile: Profile) -> QuerySet[Allergy]:
    """Retorna todas as alergias cadastradas de um perfil."""
    return Allergy.objects.filter(profile=profile).order_by("allergen_name")
