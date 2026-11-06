from rest_framework import permissions
from apps.users.models import UserRoles, ConsentType, ConsentRecord
import hashlib
import hmac
import logging

logger = logging.getLogger(__name__)


class FingerprintPermission(permissions.BasePermission):
    """
    Permissão que valida o fingerprint do dispositivo.
    """
    def has_permission(self, request, view):
        # Ignora endpoints de autenticação (login, refresh, registro, etc.)
        if request.path.startswith('/api/auth/'):
            return True
        
        
        if request.path.startswith('/api/public/'):
            return True

        # Se o usuário não está autenticado, a permissão IsAuthenticated já barrará,
        # mas retornamos True aqui para não conflitar (deixamos o IsAuthenticated tratar)
        if not request.user or not request.user.is_authenticated:
            return True

        # Validação do fingerprint
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            logger.warning("Fingerprint ausente")
            return False

        token = request.auth
        if not token:
            return False

        try:
            fingerprint_hash_from_token = token.payload.get('fingerprint_hash')
            if not isinstance(fingerprint_hash_from_token, str) or not fingerprint_hash_from_token:
                logger.warning("Token sem fingerprint válido")
                return False
            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            if not hmac.compare_digest(computed_hash, fingerprint_hash_from_token):
                logger.warning("Fingerprint incompatível com o token")
                return False
            return True
        except (AttributeError, TypeError, ValueError):
            logger.warning("Formato inválido na validação de fingerprint")
            return False

class IsSelfOrAdmin(permissions.BasePermission):
    """
    Permite acesso apenas se o usuário logado for o próprio dono da conta ou um Admin.
    """
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
            
        return obj == request.user or request.user.role == UserRoles.ADMIN or request.user.is_staff


class IsAdminUserRole(permissions.BasePermission):
    """
    Permite acesso apenas a usuários com o papel ADMIN no modelo.
    """
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            (request.user.role == UserRoles.ADMIN or request.user.is_staff)
        )


class HasHealthDataConsent(permissions.BasePermission):
    """
    Garante que o usuário possui um consentimento ativo (não revogado) 
    para processamento de DADOS SENSÍVEIS DE SAÚDE.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
            
        return ConsentRecord.objects.filter(
            user=request.user,
            consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
            revoked_at__isnull=True
        ).exists()  