import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from apps.sharing.models import AuditAction
from common.services import log_audit_action
from apps.treatments.models import (
    Treatment,
    StatusTreatments,
)
from apps.treatments.services import check_local_interactions
from apps.treatments.services import (
    check_interactions_fallback,
)


logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def check_fallback_interactions_task(self, treatment_id: str):
    """
    Task assíncrona que consulta o fallback externo (CRF-MG) para
    interações não cobertas localmente.

    Fluxo:
        1. Busca o Treatment recém-criado.
        2. Verifica interações locais para saber o que já está coberto.
        3. Consulta o fallback apenas para os tratamentos não cobertos.
        4. Loga cada consulta externa em AccessAuditLog (LGPD).
        5. Se encontrar interação GRAVE, envia email ao dono do perfil.
    """
    try:
        treatment = Treatment.objects.select_related(
            'profile', 'profile__owner_user', 'medication'
        ).get(id=treatment_id)
    except Treatment.DoesNotExist:
        logger.warning(f"[Fallback] Tratamento {treatment_id} não existe.")
        return

    medication = treatment.medication
    if not medication or not medication.active_principle:
        # Tratamento com custom_medication_name ou sem princípio ativo
        return

    profile = treatment.profile

    # Tratamentos ativos do mesmo perfil (excluindo este)
    active = Treatment.objects.filter(
        profile=profile, status=StatusTreatments.ATIVO
    ).exclude(id=treatment.id).select_related('medication')

    # Local já cobre quais medicamentos?
    local_alerts = check_local_interactions(medication, active)
    local_ids = {a['medication_id'] for a in local_alerts}

    fallback_alerts = []
    for other in active:
        if not other.medication_id or str(other.medication_id) in local_ids:
            continue
        if not other.medication or not other.medication.active_principle:
            continue

        # ── Auditoria (LGPD) ──────────────────────────────
        # Registra a intenção de consulta externa ANTES de chamar a API.
        # Motivo: rastrear toda tentativa de consulta, mesmo as que falharem.
        # Justificativa LGPD: o titular tem direito de saber quando seus dados
        # (princípios ativos) foram compartilhados com terceiros.
        log_audit_action(
            acting_user=profile.owner_user,
            profile=profile,
            action=AuditAction.CONSULTA_INTERACAO_EXTERNA,
            resource_type='MEDICATION_INTERACTION_FALLBACK',
            resource_id=treatment.id,
            request=None,
        )

        # Chamada ao fallback
        try:
            fb = check_interactions_fallback(
                medication.active_principle,
                other.medication.active_principle,
            )
        except Exception as exc:
            logger.exception(f"[Fallback] Erro inesperado: {exc}")
            continue

        for a in fb:
            fallback_alerts.append({
                'severity': a.get('severity', 'MODERADA'),
                'description': a.get('description', ''),
                'medication': other.medication.commercial_name,
                'medication_id': str(other.medication.id),
                'source': a.get('source', 'crf-mg'),
            })

    # Notifica apenas em interações GRAVES
    grave_alerts = [a for a in fallback_alerts if a['severity'] == 'GRAVE']
    if grave_alerts:
        _send_grave_alert_email(profile, treatment, grave_alerts)

    logger.info(
        f"[Fallback] Tratamento {treatment_id}: "
        f"{len(fallback_alerts)} alertas (GRAVE={len(grave_alerts)})"
    )
    return {
        'fallback_alerts': len(fallback_alerts),
        'grave_alerts': len(grave_alerts),
    }


def _send_grave_alert_email(profile, treatment, grave_alerts):
    """Envia email ao dono do perfil quando há interação GRAVE via fallback."""
    med_name = (
        treatment.medication.commercial_name
        if treatment.medication else
        treatment.custom_medication_name or 'Medicamento'
    )

    lines = [
        f"⚠️ Interação medicamentosa GRAVE detectada para {profile.full_name}.",
        "",
        f"Medicamento novo: {med_name}",
        "",
        "Interações encontradas:",
    ]
    for a in grave_alerts:
        lines.append(f"  • {a['medication']}: {a['description']}")
    lines.append("")
    lines.append("Consulte um médico ou farmacêutico antes de usar essa combinação.")
    lines.append("")
    lines.append("— Vitaly Health Track")

    try:
        send_mail(
            subject=f"[Vitaly] ⚠️ Interação grave detectada — {profile.full_name}",
            message="\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[profile.owner_user.email],
            fail_silently=True,
        )
    except Exception as exc:
        logger.exception(f"[Fallback] Erro ao enviar email: {exc}")
