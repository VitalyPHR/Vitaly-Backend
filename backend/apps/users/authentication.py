import logging

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)


class CookieJWTAuthentication(JWTAuthentication):
    """
    Autenticação JWT via header (Swagger/Postman) ou cookie HttpOnly.

    ⚠️ Regra de ouro: NUNCA levantar exceção aqui.
    A decisão de bloquear acesso é sempre da permissão (`IsAuthenticated`),
    não da camada de autenticação. Assim, views com `AllowAny`
    (login, refresh, social, logout) continuam funcionando mesmo
    quando o cookie está sujo/expirado.
    """

    def authenticate(self, request):
        # 1. Header Authorization
        header = self.get_header(request)
        if header is not None:
            raw_token = self.get_raw_token(header)
            if raw_token is not None:
                try:
                    validated = self.get_validated_token(raw_token)
                    return self.get_user(validated), validated
                except (InvalidToken, TokenError) as exc:
                    logger.debug("[Auth] Header inválido: %s", type(exc).__name__)
                    # Não retorna nada — cai para o cookie abaixo

        # 2. Cookie vitaly_access
        raw_token = request.COOKIES.get('vitaly_access')
        if raw_token is None:
            return None

        try:
            validated = self.get_validated_token(raw_token)
            return self.get_user(validated), validated
        except (InvalidToken, TokenError) as exc:
            logger.debug("[Auth] Cookie inválido: %s", type(exc).__name__)
            return None