import secrets
from typing import List, Optional
from django.db import transaction
from django.utils import timezone
from apps.emergency.models import (
    EmergencyProfile,
    EmergencyContact,
    SosEventsLog,
    SosNotification,
    StatusSosEvents,
)
from apps.users.models import Profile
from apps.emergency.tasks import dispatch_sos_notifications
from apps.sharing.models import AuditAction
from common.services import log_audit_action


def generate_unique_public_token() -> str:
    """Gera um token seguro e único para leitura do QR Code de emergência."""
    while True:
        token = secrets.token_urlsafe(16)
        if not EmergencyProfile.objects.filter(public_token=token).exists():
            return token


@transaction.atomic
def create_or_update_emergency_profile(
    profile: Profile,
    blood_type: str = None,
    weight_kg=None,
    is_organ_donor: bool = False,
    allergies_list: str = None,
    continuous_medications: str = None,
    surgical_history: str = None,
    chronic_conditions_list: str = None,
    additional_notes: str = None,
) -> EmergencyProfile:
    """Cria ou atualiza a Ficha de Emergência do perfil de forma atômica."""
    emergency_profile, created = EmergencyProfile.objects.get_or_create(
        profile=profile,
        defaults={'public_token': generate_unique_public_token()}
    )

    emergency_profile.blood_type = blood_type
    emergency_profile.weight_kg = weight_kg
    emergency_profile.is_organ_donor = is_organ_donor
    emergency_profile.allergies_list = allergies_list
    emergency_profile.continuous_medications = continuous_medications
    emergency_profile.surgical_history = surgical_history
    emergency_profile.chronic_conditions_list = chronic_conditions_list
    emergency_profile.additional_notes = additional_notes
    emergency_profile.save()

    return emergency_profile


@transaction.atomic
def trigger_sos_alert(
    profile: Profile,
    trigger_source: str,
    latitude=None,
    longitude=None,
    accuracy_meters: int = None,
    triggered_by_user=None,
    request=None,
) -> SosEventsLog:
    """
    1. Registra o evento de SOS.
    2. Busca todos os contatos de emergência do perfil.
    3. Cria automaticamente registros de notificação para cada contato.
    """
    sos_event = SosEventsLog.objects.create(
        profile=profile,
        trigger_source=trigger_source,
        latitude=latitude,
        longitude=longitude,
        accuracy_meters=accuracy_meters,
        status=StatusSosEvents.ALERTA_DISPARADO
    )

    contacts = EmergencyContact.objects.filter(profile=profile)
    notifications = [
        SosNotification(sos_event=sos_event, emergency_contact=contact)
        for contact in contacts
    ]
    
    if notifications:
        SosNotification.objects.bulk_create(notifications)
    
    
    log_audit_action(
        acting_user=triggered_by_user or profile.owner_user,
        profile=profile,
        action=AuditAction.CRIACAO,
        resource_type='SOS_EVENT',
        resource_id=sos_event.id,
        request=request
    )
        
    transaction.on_commit(
        lambda: dispatch_sos_notifications.delay(str(sos_event.id))
    )

    return sos_event


def resolve_sos_alert(
    sos_event: SosEventsLog,
    resolved_by_user,
    new_status: str = StatusSosEvents.RESOLVIDO
) -> SosEventsLog:
    """Atualiza o evento SOS para resolvido ou falso alarme com o usuário responsável."""
    sos_event.status = new_status
    sos_event.resolved_by_user = resolved_by_user
    sos_event.resolved_at = timezone.now()
    sos_event.save()
    return sos_event