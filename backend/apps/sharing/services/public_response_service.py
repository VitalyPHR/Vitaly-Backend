"""
Serviços que montam a resposta pública por scope.

Cada função recebe um `SharedLink` já validado e devolve o dicionário
de dados que será embutido no campo `data` da resposta pública.
"""

from django.utils import timezone

from apps.emergency.serializers import EmergencyProfilePublicSerializer
from apps.records.selectors.allergy_selectors import get_profile_allergies
from apps.records.models import (
    MedicalDocument,
    VaccinationRecord,
    LabResult,
)


# ═══════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════
def _build_emergency_block(profile):
    """Retorna os dados do perfil crítico (se existir)."""
    ep = getattr(profile, 'emergency_profile', None)
    if not ep:
        return None
    return EmergencyProfilePublicSerializer(ep).data


def _build_active_treatments_block(profile):
    """
    Retorna os tratamentos ativos do perfil, com dosagem e frequência.
    Não expõe dados de estoque nem histórico de doses.
    """
    from apps.treatments.models import Treatment, StatusTreatments

    treatments = Treatment.objects.filter(
        profile=profile, status=StatusTreatments.ATIVO
    ).select_related('medication').order_by('created_at')

    result = []
    for t in treatments:
        result.append({
            'medication': (
                t.medication.commercial_name if t.medication
                else t.custom_medication_name
            ),
            'active_principle': (
                t.medication.active_principle if t.medication else None
            ),
            'dosage_instruction': t.dosage_instruction,
            'interval_minutes': t.interval_minutes,
            'start_datetime': t.start_datetime,
            'end_datetime': t.end_datetime,
            'prescribing_doctor_name': t.prescribing_doctor_name,
        })
    return result


def _build_vaccines_block(profile, limit=10):
    """Últimas `limit` vacinas administradas."""
    qs = VaccinationRecord.objects.filter(profile=profile).order_by('-administered_at')[:limit]
    return [
        {
            'vaccine_name': v.vaccine_name,
            'dose_label': v.dose_label,
            'administered_at': v.administered_at,
            'next_dose_due_at': v.next_dose_due_at,
        }
        for v in qs
    ]


def _build_lab_results_block(profile, limit=15):
    """
    Últimos `limit` exames laboratoriais. Inclui flag `is_abnormal`
    para facilitar a leitura médica.
    """
    qs = LabResult.objects.filter(profile=profile).order_by('-collected_at')[:limit]
    results = []
    for lab in qs:
        abnormal = None
        if lab.result_value is not None:
            if lab.reference_range_low is not None and lab.result_value < lab.reference_range_low:
                abnormal = 'below'
            elif lab.reference_range_high is not None and lab.result_value > lab.reference_range_high:
                abnormal = 'above'
        results.append({
            'test_name': lab.test_name,
            'result_value': lab.result_value,
            'result_unit': lab.result_unit,
            'reference_range_low': lab.reference_range_low,
            'reference_range_high': lab.reference_range_high,
            'collected_at': lab.collected_at,
            'is_abnormal': abnormal,
        })
    return results


def _build_documents_block(profile, limit=5):
    """Últimos `limit` documentos (metadados apenas, sem URL assinada)."""
    qs = MedicalDocument.objects.filter(profile=profile).order_by('-uploaded_at')[:limit]
    return [
        {
            'id': str(d.id),
            'title': d.title,
            'document_type': d.document_type,
            'document_date': d.document_date,
            'issuing_doctor_name': d.issuing_doctor_name,
            'issuing_institution': d.issuing_institution,
            'uploaded_at': d.uploaded_at,
        }
        for d in qs
    ]


def _build_allergies_block(profile):
    """Alergias estruturadas (complementa o bloco crítico)."""
    qs = get_profile_allergies(profile).select_related('allergen')
    return [
        {
            'allergen_name': a.display_name,
            'severity': a.severity,
            'reaction_notes': a.reaction_notes,
        }
        for a in qs
    ]


# ═══════════════════════════════════════════════════════════════
# BUILDERS POR SCOPE
# ═══════════════════════════════════════════════════════════════
def build_emergency_response(shared_link):
    """Scope = PERFIL_EMERGENCIA."""
    profile = shared_link.profile
    return _build_emergency_block(profile) or {}


def build_document_response(shared_link):
    """Scope = DOCUMENTO_UNICO."""
    doc_id = shared_link.resource_id
    if not doc_id:
        return {}

    doc = MedicalDocument.objects.filter(
        id=doc_id, profile=shared_link.profile
    ).first()
    if not doc:
        return {}

    return {
        'id': str(doc.id),
        'title': doc.title,
        'document_type': doc.document_type,
        'document_date': doc.document_date,
        'issuing_doctor_name': doc.issuing_doctor_name,
        'issuing_institution': doc.issuing_institution,
        'storage_url': doc.storage_url,   # URL assinada (S3/MinIO)
        'uploaded_at': doc.uploaded_at,
    }


def build_full_record_response(shared_link):
    """
    Scope = PRONTUARIO_COMPLETO.
    Super resumo estruturado, não um dump completo.
    """
    profile = shared_link.profile

    return {
        'patient': {
            'full_name': profile.full_name,
            'gender_biologic': profile.gender_biologic,
            'date_of_birth': profile.date_of_birth,
        },
        'emergency_profile': _build_emergency_block(profile),
        'allergies': _build_allergies_block(profile),
        'active_treatments': _build_active_treatments_block(profile),
        'recent_vaccines': _build_vaccines_block(profile, limit=10),
        'recent_lab_results': _build_lab_results_block(profile, limit=15),
        'recent_documents': _build_documents_block(profile, limit=5),
        'generated_at': timezone.now(),
    }
