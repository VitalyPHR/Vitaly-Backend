from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from apps.emergency.models import EmergencyProfile, EmergencyContact
from apps.emergency.cache import (
    invalidate_profile_cache,
    invalidate_public_cache,
)
from apps.records.models import Allergy


@receiver([post_save, post_delete], sender=EmergencyProfile)
def on_emergency_profile_change(sender, instance, **kwargs):
    """Qualquer alteração no perfil crítico limpa o cache."""
    invalidate_profile_cache(
        profile_id=instance.profile_id,
        public_token=instance.public_token,
    )


@receiver([post_save, post_delete], sender=EmergencyContact)
def on_emergency_contact_change(sender, instance, **kwargs):
    """Qualquer alteração em contatos limpa o cache do perfil e o público."""
    # Busca o token associado (se existir)
    try:
        ep = EmergencyProfile.all_objects.get(profile_id=instance.profile_id)
        public_token = ep.public_token
    except EmergencyProfile.DoesNotExist:
        public_token = None

    invalidate_profile_cache(
        profile_id=instance.profile_id,
        public_token=public_token,
    )


@receiver([post_save, post_delete], sender=Allergy)
def on_allergy_change(sender, instance, **kwargs):
    """Qualquer alteração em alergias limpa o cache do perfil e o público."""
    # Busca o token associado (se existir)
    try:
        ep = EmergencyProfile.all_objects.get(profile_id=instance.profile_id)
        public_token = ep.public_token
    except EmergencyProfile.DoesNotExist:
        public_token = None

    invalidate_profile_cache(
        profile_id=instance.profile_id,
        public_token=public_token,
    )