from django.db import transaction
from django.utils import timezone
from apps.users.models import User, ConsentRecord, ConsentType, UserRoles

@transaction.atomic
def create_user_with_initial_consent(
    email: str,
    password: str,
    terms_version: str,
    ip_address: str = None,
    role: str = UserRoles.USUARIO_PRINCIPAL
) -> User:
    """
    Cria um novo usuário no sistema e registra automaticamente 
    os consentimentos obrigatórios de Termos de Uso e Dados de Saúde.
    """
    # 1. Cria o usuário utilizando o Manager customizado
    user = User.objects.create_user(
        email=email,
        password=password,
        role=role
    )

    # 2. Registra o aceite dos Termos de Uso
    register_consent(
        user=user,
        consent_type=ConsentType.TERMOS_DE_USO,
        terms_version=terms_version,
        ip_address=ip_address
    )

    # 3. Registra o aceite de Tratamento de Dados Sensíveis de Saúde (LGPD)
    register_consent(
        user=user,
        consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
        terms_version=terms_version,
        ip_address=ip_address
    )

    return user


def register_consent(
    user: User,
    consent_type: str,
    terms_version: str,
    ip_address: str = None
) -> ConsentRecord:
    """Registra um novo termo/consentimento assinado pelo usuário."""
    return ConsentRecord.objects.create(
        user=user,
        consent_type=consent_type,
        terms_version=terms_version,
        ip_address=ip_address
    )


def revoke_consent(user: User, consent_type: str) -> bool:
    """Revoga todos os consentimentos ativos de determinado tipo para o usuário."""
    active_records = ConsentRecord.objects.filter(
        user=user,
        consent_type=consent_type,
        revoked_at__isnull=True
    )
    
    if not active_records.exists():
        return False

    active_records.update(revoked_at=timezone.now())
    return True