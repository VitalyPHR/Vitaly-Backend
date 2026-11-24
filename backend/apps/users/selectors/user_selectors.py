from typing import Optional
from django.db.models import QuerySet
from apps.users.models import User, ConsentRecord, ConsentType, Profile, ProfileTypes


def get_account_profile(user: User) -> Optional[Profile]:
    return Profile.objects.filter(owner_user=user, profile_type=ProfileTypes.TITULAR).first() or (
        Profile.objects.filter(linked_user=user).first()
    )

def get_user_by_id(user_id: str) -> Optional[User]:
    """Busca um usuário pelo ID em UUID."""
    try:
        return User.objects.get(id=user_id, is_active=True)
    except User.DoesNotExist:
        return None


def get_user_by_email(email: str) -> Optional[User]:
    """Busca um usuário pelo e-mail (normalizado)."""
    return User.objects.filter(email__iexact=email, is_active=True).first()


def has_active_consent(user: User, consent_type: str) -> bool:
    """Verifica se o usuário possui consentimento ativo para determinado tipo."""
    return ConsentRecord.objects.filter(
        user=user,
        consent_type=consent_type,
        revoked_at__isnull=True
    ).exists()


def get_user_consent_history(user: User) -> QuerySet[ConsentRecord]:
    """Retorna todo o histórico de consentimentos de um usuário."""
    return ConsentRecord.objects.filter(user=user).order_by('-granted_at')
