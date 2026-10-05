from django.db.models import Q
from django.shortcuts import get_object_or_404
from apps.users.models import Profile


def accessible_profile(user, profile_id):
    # Vínculos excluídos logicamente não concedem acesso.
    profiles = Profile.objects.filter(
        Q(owner_user=user) | Q(linked_user=user) |
        Q(caregiver_links__caregiver_user=user, caregiver_links__status='ATIVO',
          caregiver_links__deleted_at__isnull=True,
          caregiver_links__permission_level__in=['VISUALIZACAO', 'GESTAO_COMPLETA'])
    ).distinct()
    return get_object_or_404(profiles, pk=profile_id)
