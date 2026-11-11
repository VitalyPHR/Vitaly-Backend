import logging

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from dj_rest_auth.views import LogoutView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.sharing.models import AuditAction
from common.services import log_audit_action
from apps.users.models import Profile

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Constantes de módulo (fora da classe)
# ─────────────────────────────────────────────────────────────

# Nome do cookie + path usado no `set_cookie`.
# IMPORTANTE: o `path` precisa ser idêntico ao que foi usado no `set_cookie`,
# senão o navegador ignora o `delete_cookie`.
COOKIES_TO_CLEAR = (
    ('vitaly_access', '/api'),
    ('vitaly_refresh', '/api'),
    ('vitaly_fingerprint', '/'),
    ('csrftoken', '/'),
    ('sessionid', '/'),
)


class CustomLogoutView(LogoutView):
    """
    Logout sempre limpa os cookies, **mesmo** quando:
      - O usuário não está autenticado (cookie expirado/inválido)
      - O refresh token já foi blacklistado
    Isso garante que o frontend consiga sair de um estado inconsistente.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        # 1. Tenta invalidar o refresh token — se falhar, segue o baile
        refresh_token = request.COOKIES.get('vitaly_refresh')
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except Exception as exc:
                logger.debug("[Logout] refresh token já inválido: %s", exc)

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

        # 4. Apaga todos os cookies de sessão
        # Dupla chamada: `delete_cookie` + `set_cookie(max_age=0)`.
        # Alguns navegadores só respeitam uma das duas formas.
        for name, path in COOKIES_TO_CLEAR:
            response.delete_cookie(name, path=path, samesite='Lax')
            response.set_cookie(
                name,
                value='',
                max_age=0,
                path=path,
                samesite='Lax',
            )

        return response