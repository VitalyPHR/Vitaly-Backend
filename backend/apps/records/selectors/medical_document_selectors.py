from django.db.models import QuerySet
from apps.records.models import (
    MedicalDocument,
)
from apps.users.models import Profile

def get_profile_medical_documents(profile: Profile) -> QuerySet[MedicalDocument]:
    """Retorna os documentos médicos ativos (não deletados) de um perfil."""
    return MedicalDocument.objects.filter(
        profile=profile,
        deleted_at__isnull=True
    ).order_by('-uploaded_at')