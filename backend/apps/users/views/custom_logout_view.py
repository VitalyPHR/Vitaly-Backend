import logging

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from dj_rest_auth.views import LogoutView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.sharing.models import AuditAction
from apps.users.session_cookies import clear_session_cookies
from common.services import log_audit_action
from apps.users.models import Profile

logger = logging.getLogger(__name__)


class CustomLogoutView(LogoutView):
    """
    Logout sempre limpa os cookies, **mesmo** quando:
      - O usuário não está autenticado (cookie expirado/inválido)
      - O refresh token já foi blacklistado
    Isso garante que o frontend consiga sair de um estado inconsistente.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        refresh_token = request.COOKIES.get('vitaly_refresh')
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                logger.debug("[Logout] refresh token já inválido")

        # 2. Log de auditoria (só se deu pra identificar o usuário)
        if request.user and request.user.is_authenticated:
            log_audit_action(
                acting_user=request.user,
                profile=Profile.objects.filter(owner_user=request.user).first(),
                action=AuditAction.LOGOUT,
                resource_type='AUTH',
                resource_id=request.user.id,
                request=request,
            )

        # 3. Resposta
        response = Response(
            {'detail': 'Logout realizado com sucesso'},
            status=status.HTTP_200_OK,
        )

        clear_session_cookies(response, request)
        response.delete_cookie('csrftoken', samesite='Lax')
        response.delete_cookie('sessionid', samesite='Lax')
        return response
