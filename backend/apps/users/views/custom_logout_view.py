from rest_framework import status
from rest_framework.response import Response
from dj_rest_auth.views import LogoutView
from rest_framework_simplejwt.tokens import RefreshToken
from apps.sharing.models import AccessAuditLog, AuditAction
from common.services import log_audit_action
import logging

logger = logging.getLogger(__name__)

class CustomLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        # O logout padrão do dj-rest-auth usa o refresh token enviado via cookie ou body
        # Como estamos usando cookie HttpOnly, devemos obtê-lo do request.COOKIES
        current_user = request.user
        user_authenticated = current_user.is_authenticated
        
        
        refresh_token = request.COOKIES.get('vitaly_refresh')
        
        if refresh_token:
            try:
                # Invalida o refresh token
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception as e:
                logger.error(f"Erro ao invalidar refresh token: {e}")

        # Remover cookies
        response = Response({'detail': 'Logout realizado com sucesso'}, status=status.HTTP_200_OK)
        response.delete_cookie('vitaly_access', path='/api')
        response.delete_cookie('vitaly_refresh', path='/api')
        response.delete_cookie('vitaly_fingerprint', path='/')

        # Log de logout
        if user_authenticated:
            log_audit_action(
                acting_user=current_user,
                action=AuditAction.LOGOUT,
                resource_type='AUTH',
                resource_id=request.user.id,
                request=request
            )
            
            print(f"Logout realizado para o usuário: {current_user.email}")
        return response