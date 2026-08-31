from django.db.models import QuerySet, Q
from apps.records.models import (
    StatusCaregiver,
)

from apps.users.models import Profile

def get_user_accessible_profiles(user) -> QuerySet[Profile]:
    """Retorna todos os perfis que o usuário é dono ou tem vínculo ativo como cuidador."""
    return Profile.objects.filter(
        Q(owner_user=user) | 
        Q(linked_user=user) | 
        Q(caregiver_links__caregiver_user=user, caregiver_links__status=StatusCaregiver.ATIVO)
    ).distinct()