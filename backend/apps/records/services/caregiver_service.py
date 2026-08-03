import uuid
from apps.records.models import (
    Profile,
    CaregiverLink,
    StatusCaregiver,
    CaregiverPermissionLevel,
)


def invite_caregiver(
    dependent_profile: Profile,
    caregiver_user,
    permission_level: str = CaregiverPermissionLevel.VISUALIZACAO,
) -> CaregiverLink:
    """Cria ou atualiza um convite de cuidador para um perfil dependente."""
    link, created = CaregiverLink.objects.get_or_create(
        caregiver_user=caregiver_user,
        dependent_profile=dependent_profile,
        defaults={
            "permission_level": permission_level,
            "status": StatusCaregiver.PENDENTE,
            "invite_token": str(uuid.uuid4()),
        },
    )

    if not created and link.status == StatusCaregiver.REVOGADO:
        link.status = StatusCaregiver.PENDENTE
        link.permission_level = permission_level
        link.save()

    return link
